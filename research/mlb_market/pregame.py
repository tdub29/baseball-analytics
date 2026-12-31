"""Export final game availability and the archived first-pitch benchmark locally."""

import argparse
import csv
import gzip
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
from functools import partial
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pyarrow.parquet as pq

from engine import Engine
from games import epoch_ms, home_outcome


FIELDS = (
    "game_pk", "date", "home", "away", "first_ms", "last_ms", "completed", "home_runs",
    "away_runs", "reason", "close_ms", "close",
)
EASTERN = ZoneInfo("America/New_York")
STALE_MS = 30_000


def eastern_day(ms):
    return datetime.fromtimestamp(ms / 1_000, tz=EASTERN).date()


def completed_game(row, feeds):
    pk = row["game_pk"]
    with gzip.open(feeds / f"{pk}.json.gz", "rt", encoding="utf-8") as stream:
        raw = json.load(stream)
    info = raw["gameData"]
    status = info["status"]
    dates = info["datetime"]
    teams = info["teams"]
    live = raw["liveData"]
    if (
        raw["gamePk"] != pk
        or info["game"]["pk"] != pk
        or info["game"]["type"] != "R"
        or dates["officialDate"] != row["date"].isoformat()
        or status["abstractGameState"] != "Final"
        or not status["detailedState"].startswith(("Final", "Game Over", "Completed Early"))
    ):
        raise ValueError(f"Expected the final regular-season feed for {pk}")
    for side in ("home", "away"):
        if (
            teams[side]["abbreviation"].upper() != row[side]
            or live["linescore"]["teams"][side]["runs"] != row[side + "_runs"]
        ):
            raise ValueError(f"MLB teams or score differ from the archived linkage for {pk}")
    if row["home_runs"] == row["away_runs"]:
        raise ValueError(f"Tied final requires an explicit binary label decision for {pk}")

    plays = live["plays"]["allPlays"]
    first_pitch = next(
        (evt.get("startTime") for play in plays for evt in play["playEvents"] if evt.get("isPitch")), None
    )
    if not first_pitch or epoch_ms(first_pitch) != row["first_ms"]:
        raise ValueError(f"First pitch differs from the archived linkage for {pk}")
    play_ends = []
    for play in plays:
        play_ends.extend(t for t in (play.get("playEndTime"), play["about"].get("endTime")) if t)
        play_ends.extend(event["endTime"] for event in play["playEvents"] if event.get("endTime"))
    last_ms = max((epoch_ms(t) for t in play_ends), default=row["last_ms"])
    if last_ms is None or last_ms < row["first_ms"] or (row["last_ms"] and last_ms < row["last_ms"]):
        raise ValueError(f"Missing or inconsistent completion timestamp for {pk}")

    completed = max(row["date"], eastern_day(last_ms))
    if dates.get("resumeDate"):
        completed = max(completed, date.fromisoformat(dates["resumeDate"]))
    if dates.get("resumeDateTime"):
        completed = max(completed, eastern_day(epoch_ms(dates["resumeDateTime"])))
    resumed = any(dates.get(k) for k in ("resumeDate", "resumeDateTime", "resumedFromDate", "resumedFromDateTime"))
    return last_ms, completed, resumed, teams


def archived_closes(root, games):
    database = Engine(root)
    quote = database.rows(
        "SELECT game_pk, open_ms, close_ms, close_price FROM mlb.pregame", max_execution_time=90
    )
    indexed = {r["game_pk"]: r for r in quote}
    linked = {r["game_pk"] for r in games.to_pylist() if not r["reason"]}
    if len(indexed) != len(quote) or set(indexed) - linked:
        raise ValueError("The ClickHouse pregame view must contain unique, linked MLB games")

    # Verify the cutoff and home orientation from the saved matched fills.
    with duckdb.connect(config={"threads": 4}) as db:
        db.register("games", games)
        reference = db.execute(
            """
            WITH bars AS (
                SELECT game_pk, timestamp::BIGINT * 1000 AS ms,
                    sum(CASE WHEN (nonusdc_side='token1')=(home_token=1)
                        THEN price * token_amount ELSE (1-price)*token_amount END)
                    / sum(token_amount) AS px
                FROM read_parquet(?) AS t JOIN games AS g USING (market_id)
                WHERE g.reason = '' AND price > 0 AND price < 1 AND token_amount > 0
                  AND nonusdc_side IN ('token1','token2')
                  AND timestamp::BIGINT*1000 < first_ms
                  AND first_ms - timestamp::BIGINT*1000 <= ?
                GROUP BY game_pk, ms
            )
            SELECT game_pk, max(ms), arg_max(px, ms) FROM bars GROUP BY game_pk
            """,
            [str(root / "game-fills.parquet"), STALE_MS],
        ).fetchall()
    if {pk for pk, _, _ in reference} != {pk for pk, r in indexed.items() if r["close_ms"] is not None}:
        raise ValueError("ClickHouse and archived fills disagree on which games have a close")
    for pk, at, price in reference:
        q = indexed[pk]
        if (
            q["close_ms"] != at
            or q["close_price"] is None
            or not math.isclose(q["close_price"], price, rel_tol=1e-10, abs_tol=1e-12)
        ):
            raise ValueError(f"ClickHouse and archived home-side close disagree for {pk}")
    return indexed


def build(root, output):
    game_table = pq.read_table(root / "games.parquet")
    games = game_table.to_pylist()
    keys = {g["game_pk"] for g in games}
    if len(games) != 2429 or len(keys) != len(games) or {g["date"].year for g in games} != {2026}:
        raise ValueError("The pinned archive must contain all 2,429 2026 game keys once")
    linked = [g for g in games if not g["reason"]]
    markets = {g["market_id"] for g in linked}
    if len(games) - len(linked) != 57 or "" in markets or len(markets) != len(linked):
        raise ValueError("Expected the verified archive linkage and its 57 market omissions")
    labels = {
        row["id"]: row
        for row in pq.read_table(
            root / "markets.parquet", columns=["id", "answer1", "answer2"], filters=[("id", "in", list(markets))]
        ).to_pylist()
    }
    closes = archived_closes(root, game_table)
    feeds = root.parent / "raw" / "statsapi_feed" / "2026"
    rows, reasons = [], Counter()
    suspended = 0
    with ProcessPoolExecutor(max_workers=4) as pool:
        audit = pool.map(partial(completed_game, feeds=feeds), games, chunksize=20)
        for game, (last_ms, completed, resumed, teams) in zip(games, audit, strict=True):
            pk = game["game_pk"]
            reason = game["reason"]
            q = closes.get(pk)
            close_ms = q["close_ms"] if q else None
            close = q["close_price"] if q else None
            if not reason:
                token = home_outcome(labels[game["market_id"]], teams["away"], teams["home"])
                if token not in (1, 2) or token != game["home_token"]:
                    raise ValueError(f"Home outcome does not match the archived linkage for {pk}")
                if close_ms is None:
                    reason = "stale_close" if q is not None else "no_pregame_fill"
            if (close_ms is None) != (close is None):
                raise ValueError(f"Incomplete price or timestamp for {pk}")
            if close_ms is not None and (
                reason or not 0 < close < 1 or not 0 < game["first_ms"] - close_ms <= STALE_MS
            ):
                raise ValueError(f"Invalid pregame price window for {pk}")
            suspended += resumed
            reasons[reason or "eligible"] += 1
            rows.append({
                **{name: game[name] for name in FIELDS if name in game},
                "last_ms": last_ms, "completed": completed, "reason": reason,
                "close_ms": close_ms, "close": close,
            })

    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(".partial")
    with temp.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(output)
    print(f"{len(rows)} final games; {suspended} resumed feeds; {dict(reasons)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Local ClickHouse study directory")
    parser.add_argument("output", type=Path, help="Private CSV output")
    args = parser.parse_args()
    build(args.archive.resolve(), args.output.resolve())
