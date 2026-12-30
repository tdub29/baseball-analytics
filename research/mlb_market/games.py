"""Join archived MLB moneylines to final regular-season StatsAPI feeds."""

import argparse
import ast
import csv
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

GAME_SCHEMA = pa.schema(
    [
        ("game_pk", pa.uint32()),
        ("date", pa.date32()),
        ("away", pa.string()),
        ("home", pa.string()),
        ("away_runs", pa.int16()),
        ("home_runs", pa.int16()),
        ("first_ms", pa.int64()),
        ("scheduled_ms", pa.int64()),
        ("last_ms", pa.int64()),
        ("market_id", pa.string()),
        ("home_token", pa.uint8()),
        ("reason", pa.string()),
    ]
)
PITCH_SCHEMA = pa.schema(
    [
        ("game_pk", pa.uint32()),
        ("seq", pa.uint16()),
        ("inning", pa.uint8()),
        ("half", pa.string()),
        ("description", pa.string()),
        ("start_ms", pa.int64()),
        ("end_ms", pa.int64()),
        ("pitch_type", pa.string()),
        ("mph", pa.float32()),
        ("batter", pa.string()),
        ("pitcher", pa.string()),
        ("event", pa.string()),
        ("code", pa.string()),
    ]
)
MARKET_COLUMNS = [
    "id",
    "slug",
    "event_slug",
    "answer1",
    "answer2",
    "created_at",
    "end_date",
    "outcome_prices",
]
GAME_SLUG = re.compile(r"mlb-([a-z]+)-([a-z]+)-(2026-\d{2}-\d{2})")
# The exchange and MLB sometimes use different abbreviations for these teams.
MARKET_ALIASES = {
    "ARI": {"az"},
    "CWS": {"chw"},
    "ATH": {"oak"},
    "KC": {"kcr"},
    "LAA": {"ana"},
    "MIA": {"fla"},
    "SD": {"sdp"},
    "SF": {"sfg"},
    "TB": {"tbr"},
    "WSH": {"was", "wsh"},
}


def epoch_ms(value):
    if not value:
        return None
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError(f"Expected a timestamp with a UTC offset: {value}")
    return round(stamp.timestamp() * 1_000)


def normalize(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def team_codes(team):
    abbreviation = team["abbreviation"].upper()
    return {normalize(team.get(key)) for key in ("abbreviation", "teamCode", "fileCode")} | (
        MARKET_ALIASES.get(abbreviation, set())
    )


def team_labels(team):
    return {
        normalize(team.get(key))
        for key in ("name", "teamName", "clubName", "shortName", "abbreviation", "fileCode", "teamCode")
    } - {""}


def home_outcome(market, away, home):
    labels = [normalize(market[key]) for key in ("answer1", "answer2")]
    away_labels, home_labels = team_labels(away), team_labels(home)
    if labels[0] in away_labels - home_labels and labels[1] in home_labels - away_labels:
        return 2
    if labels[0] in home_labels - away_labels and labels[1] in away_labels - home_labels:
        return 1
    return 0


def extract_feed(feed, game_pk, official_date):
    data = feed["gameData"]
    game = data["game"]
    dates = data["datetime"]
    status = data["status"]
    teams = data["teams"]
    if (
        int(feed["gamePk"]) != game_pk
        or int(game["pk"]) != game_pk
        or dates["officialDate"] != official_date.isoformat()
        or game["type"] != "R"
        or status["abstractGameState"] != "Final"
    ):
        raise ValueError(f"Feed does not match completed regular-season game {game_pk}")
    plays = feed["liveData"]["plays"]["allPlays"]
    pitches = []
    for play in plays:
        about = play["about"]
        matchup = play.get("matchup") or {}
        batter = (matchup.get("batter") or {}).get("fullName") or ""
        pitcher = (matchup.get("pitcher") or {}).get("fullName") or ""
        events = play["playEvents"]
        changes = {
            (event.get("details") or {}).get("eventType"): index
            for index, event in enumerate(events)
            if not event.get("isPitch")
        }
        last_pitch = max((i for i, event in enumerate(events) if event.get("isPitch")), default=-1)
        result = (play.get("result") or {}).get("eventType") or ""
        terminating_pitch = False
        if result and last_pitch != -1:
            batter_id = (matchup.get("batter") or {}).get("id")
            # Batter movement ties the result to a pitch even when a review follows it.
            batter_event_indices = [
                runner["details"]["playIndex"]
                for runner in play.get("runners", ())
                if runner.get("movement", {}).get("originBase") is None
                and runner.get("details", {}).get("runner", {}).get("id") == batter_id
                and batter_id is not None
                and runner["details"].get("playIndex") is not None
            ]
            terminating_pitch = (
                events[last_pitch].get("index") == batter_event_indices[-1]
                if batter_event_indices
                else last_pitch == len(events) - 1
            )
        for index, event in enumerate(events):
            if event.get("isPitch") is not True:
                continue
            start_ms, end_ms = epoch_ms(event.get("startTime")), epoch_ms(event.get("endTime"))
            details = event.get("details") or {}
            pitches.append(
                {
                    "game_pk": game_pk,
                    "seq": len(pitches) + 1,
                    "inning": about["inning"],
                    "half": about["halfInning"].capitalize(),
                    "description": details.get("description") or "",
                    "start_ms": start_ms,
                    "end_ms": end_ms
                    if start_ms is None or end_ms is None or end_ms >= start_ms
                    else None,
                    "pitch_type": (details.get("type") or {}).get("description") or "",
                    "mph": (event.get("pitchData") or {}).get("startSpeed"),
                    # The matchup gives the final participants in a plate appearance.
                    "batter": batter if index > changes.get("offensive_substitution", -1) else "",
                    "pitcher": pitcher if index > changes.get("pitching_substitution", -1) else "",
                    "event": result if terminating_pitch and index == last_pitch else "",
                    "code": details.get("code") or "",
                }
            )

    scores = feed["liveData"]["linescore"]["teams"]
    first_ms = pitches[0]["start_ms"] if pitches else None
    last_ms = pitches[-1]["end_ms"] if pitches else None
    scheduled_ms = epoch_ms(dates.get("dateTime"))
    reason = ""
    if game.get("doubleHeader") != "N" or game.get("gameNumber") != 1:
        reason = "doubleheader"
    elif dates.get("originalDate") != dates["officialDate"] or any(
        (dates.get(key) or game.get(key))
        for key in (
            "rescheduleDate",
            "rescheduledFrom",
            "rescheduleGameDate",
            "rescheduledFromDate",
            "resumeDate",
            "resumedFrom",
            "resumeGameDate",
            "resumedFromDate",
        )
    ):
        reason = "rescheduled_or_suspended"
    elif first_ms is None:
        reason = "missing_first_pitch"
    elif last_ms is not None and last_ms - first_ms > 8 * 60 * 60 * 1_000:
        reason = "rescheduled_or_suspended"
    return (
        {
            "game_pk": game_pk,
            "date": official_date,
            "away": teams["away"]["abbreviation"].upper(),
            "home": teams["home"]["abbreviation"].upper(),
            "away_runs": scores["away"]["runs"],
            "home_runs": scores["home"]["runs"],
            "first_ms": first_ms,
            "scheduled_ms": scheduled_ms,
            "last_ms": last_ms,
            "market_id": "",
            "home_token": 0,
            "reason": reason,
        },
        pitches,
        teams,
    )


def moneyline_index(rows):
    index = defaultdict(list)
    for market in rows:
        slug = market["event_slug"]
        if not slug or market["slug"] != slug:
            continue
        match = GAME_SLUG.fullmatch(slug)
        if match and market["id"]:
            if not re.fullmatch(r"[0-9]+", market["id"]):
                raise ValueError(f"Non-numeric Polymarket market id: {market['id']!r}")
            away_code, home_code, day = match.groups()
            index[day, away_code, home_code].append(market)
    return index


def match_moneyline(index, game, teams, series_starts=()):
    day = game["date"].isoformat()
    away, home = teams["away"], teams["home"]
    candidates = [
        market
        for a in team_codes(away) - {""}
        for h in team_codes(home) - {""}
        for market in index.get((day, a, h), ())
    ]
    if len(candidates) != 1:
        return None, 0, "ambiguous_moneyline" if candidates else "no_moneyline"
    market = candidates[0]
    created_at = market["created_at"]
    if created_at is None or round(created_at.timestamp() * 1_000) >= game["first_ms"]:
        return None, 0, "market_created_after_first_pitch"
    if market["end_date"]:
        # An archive end date exactly one week after another game can reveal a stale slug.
        archive_start_ms = round(market["end_date"].timestamp() * 1_000) - 7 * 86_400_000
        if archive_start_ms != game["scheduled_ms"] and archive_start_ms in series_starts:
            return None, 0, "archive_schedule_conflict"
    token = home_outcome(market, away, home)
    if not token:
        return None, 0, "unrecognized_outcome_labels"
    return market, token, ""


def audit_snapshot(market, home_token, game):
    try:
        values = ast.literal_eval(market["outcome_prices"] or "None")
    except (SyntaxError, ValueError):
        return "unverified"
    if not isinstance(values, list) or len(values) != 2:
        return "unverified"
    prices = [float(value) for value in values]
    if not (max(prices) >= 0.99 and min(prices) <= 0.01):
        return "unverified"
    kind = "binary_outcome" if sorted(prices) == [0, 1] else "extreme_price"
    agrees = game["home_runs"] != game["away_runs"] and (
        (prices[home_token - 1] >= 0.99) == (game["home_runs"] > game["away_runs"])
    )
    return f"{kind}_{'agrees' if agrees else 'disagrees'}"


def write_table(rows, schema, path):
    temp = path.with_suffix(".partial")
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), temp, compression="zstd")
    temp.replace(path)


def build(feeds, predictions, market_file, output):
    expected = "3f5e9ce682e690709bbe175b509d55bcdf282ae35f8ca87472f07b20fc7f102d"
    if hashlib.sha256(predictions.read_bytes()).hexdigest() != expected:
        raise ValueError("The game key file differs from the frozen 2026 v2 file")
    with predictions.open(encoding="utf-8", newline="") as stream:
        keys = [(int(row["game_pk"]), date.fromisoformat(row["Date"])) for row in csv.DictReader(stream)]
    population = dict(keys)
    if (
        len(keys) != len(population)
        or len(population) != 2429
        or {day.year for day in population.values()} != {2026}
    ):
        raise ValueError("Expected all 2,429 frozen 2026 game keys")
    games, pitches, metadata = [], [], {}
    for game_pk, day in sorted(population.items()):
        with gzip.open(feeds / f"{game_pk}.json.gz", "rt", encoding="utf-8") as stream:
            game, feed_pitches, teams = extract_feed(json.load(stream), game_pk, day)
        games.append(game)
        pitches.extend(feed_pitches)
        metadata[game_pk] = teams

    index = moneyline_index(pq.read_table(market_file, columns=MARKET_COLUMNS).to_pylist())
    day_series = Counter((g["date"], frozenset((g["away"], g["home"]))) for g in games)
    series_starts = defaultdict(set)
    for game in games:
        series_starts[game["away"], game["home"]].add(game["scheduled_ms"])
    mapping_checks = Counter()
    seen = set()
    for game in games:
        if game["reason"]:
            continue
        if day_series[game["date"], frozenset((game["away"], game["home"]))] != 1:
            game["reason"] = "duplicate_matchup_date"
            continue
        market, token, reason = match_moneyline(
            index, game, metadata[game["game_pk"]], series_starts[game["away"], game["home"]]
        )
        game["reason"] = reason
        if market is None:
            continue
        if market["id"] in seen:
            raise ValueError(f"Market assigned twice: {market['id']}")
        seen.add(market["id"])
        game["market_id"], game["home_token"] = market["id"], token
        audit = audit_snapshot(market, token, game)
        mapping_checks[audit] += 1
        if audit.endswith("_disagrees"):
            print(f"{audit} for game {game['game_pk']}, market {market['id']}")

    output.mkdir(parents=True, exist_ok=True)
    write_table(games, GAME_SCHEMA, output / "games.parquet")
    write_table(pitches, PITCH_SCHEMA, output / "pitches.parquet")
    write_table([g for g in games if g["reason"]], GAME_SCHEMA, output / "excluded.parquet")
    print("Games:", dict(Counter(g["reason"] or "matched" for g in games)))
    print("Market snapshot audit:", dict(mapping_checks))
    print(
        f"Pitches: {len(pitches):,}. Missing start: {sum(p['start_ms'] is None for p in pitches):,}."
        f" Missing or reversed end: {sum(p['end_ms'] is None for p in pitches):,}."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feeds", type=Path)
    parser.add_argument("predictions", type=Path, help="Frozen CSV used only for game IDs and dates")
    parser.add_argument("market_file", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.feeds, args.predictions, args.market_file, args.output)
