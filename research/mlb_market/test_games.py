import unittest
from datetime import date, datetime, timedelta, timezone

from games import audit_snapshot, extract_feed, match_moneyline, moneyline_index

DAY = date(2026, 4, 15)
SLUG = "mlb-tex-oak-2026-04-15"
TEAMS = {
    "away": {"abbreviation": "TEX", "teamName": "Rangers", "name": "Texas Rangers"},
    "home": {"abbreviation": "ATH", "teamName": "Athletics", "name": "Athletics"},
}
FIRST = 1776290401003


def market(**fields):
    return {
        "id": "10001",
        "event_slug": SLUG,
        "slug": SLUG,
        "answer1": "Athletics",
        "answer2": "Texas Rangers",
        "created_at": datetime(2026, 4, 14, tzinfo=timezone.utc),
        "outcome_prices": "['1', '0']",
        "end_date": None,
        **fields,
    }


def feed(**game_fields):
    return {
        "gamePk": 10,
        "gameData": {
            "game": {"pk": 10, "type": "R", "doubleHeader": "N", "gameNumber": 1, **game_fields},
            "datetime": {
                "dateTime": "2026-04-15T22:00:00Z",
                "originalDate": DAY.isoformat(),
                "officialDate": DAY.isoformat(),
            },
            "status": {"abstractGameState": "Final"},
            "teams": TEAMS,
        },
        "liveData": {
            "linescore": {"teams": {"away": {"runs": 2}, "home": {"runs": 4}}},
            "plays": {
                "allPlays": [
                    {
                        "about": {"inning": 1, "halfInning": "top"},
                        "matchup": {
                            "batter": {"fullName": "Batter"},
                            "pitcher": {"fullName": "Pitcher"},
                        },
                        "playEvents": [
                            {"isPitch": False, "startTime": "2026-04-15T22:00:00Z"},
                            {
                                "isPitch": True,
                                "startTime": "2026-04-15T22:00:01.003Z",
                                "endTime": "2026-04-15T22:00:02.100Z",
                                "details": {"description": "Ball"},
                            },
                        ],
                    }
                ]
            },
        },
    }


class GameTests(unittest.TestCase):
    def test_exact_market_and_token_direction(self):
        game, _, teams = extract_feed(feed(), 10, DAY)
        good = market()
        index = moneyline_index([good, market(slug=SLUG + "-first-five")])
        self.assertEqual(match_moneyline(index, game, teams), (good, 1, ""))
        self.assertEqual(audit_snapshot(good, 1, game), "binary_outcome_agrees")
        self.assertEqual(audit_snapshot(good, 2, game), "binary_outcome_disagrees")
        self.assertEqual(audit_snapshot(market(outcome_prices='["0.5", "0.5"]'), 1, game), "unverified")
        self.assertEqual(
            audit_snapshot(market(outcome_prices='["0.999", "0.001"]'), 2, game),
            "extreme_price_disagrees",
        )
        swapped = market(answer1="Texas Rangers", answer2="Athletics")
        self.assertEqual(match_moneyline(moneyline_index([swapped]), game, teams), (swapped, 2, ""))

    def test_conservative_linkage(self):
        game, _, teams = extract_feed(feed(), 10, DAY)
        cases = [
            ([market(answer2="No")], "unrecognized_outcome_labels"),
            ([market(), market(id="10002")], "ambiguous_moneyline"),
            (
                [market(created_at=datetime(2026, 4, 16, tzinfo=timezone.utc))],
                "market_created_after_first_pitch",
            ),
            ([market(event_slug=SLUG[:-2] + "16", slug=SLUG[:-2] + "16")], "no_moneyline"),
        ]
        for rows, reason in cases:
            self.assertEqual(match_moneyline(moneyline_index(rows), game, teams), (None, 0, reason))
        other = datetime(2026, 4, 14, 18, tzinfo=timezone.utc)
        moved = market(end_date=other + timedelta(days=7))
        ind = moneyline_index([moved])
        self.assertEqual(
            match_moneyline(ind, game, teams, {int(other.timestamp() * 1000)}),
            (None, 0, "archive_schedule_conflict"),
        )
        self.assertEqual(match_moneyline(ind, game, teams), (moved, 1, ""))

    def test_feed_preserves_timestamps_and_flags_doubleheaders(self):
        game_feed = feed(doubleHeader="S", gameNumber=2)
        game, pitches, _ = extract_feed(game_feed, 10, DAY)
        self.assertEqual(
            (game["first_ms"], game["last_ms"], game["reason"]), (FIRST, FIRST + 1_097, "doubleheader")
        )
        self.assertEqual(len(pitches), 1)
        self.assertEqual(
            (pitches[0]["seq"], pitches[0]["half"], pitches[0]["pitcher"]), (1, "Top", "Pitcher")
        )
        events = game_feed["liveData"]["plays"]["allPlays"][0]["playEvents"]
        events.append({"details": {"eventType": "pitching_substitution"}})
        events.append({"isPitch": True, "startTime": "2026-04-15T22:01:00Z"})
        _, pitches, _ = extract_feed(game_feed, 10, DAY)
        self.assertEqual([row["pitcher"] for row in pitches], ["", "Pitcher"])

    def test_result_requires_the_terminating_event_to_be_a_pitch(self):
        game_feed = feed()
        play = game_feed["liveData"]["plays"]["allPlays"][0]
        play["matchup"]["batter"]["id"] = 100
        play["result"] = {"eventType": "home_run"}
        pitch = play["playEvents"][-1]
        pitch.update(index=1, details={"code": "X"})
        review = {"isPitch": False, "index": 2}
        play["playEvents"].append(review)
        play["runners"] = [
            {"details": {"runner": {"id": 100}, "playIndex": 1}, "movement": {"originBase": None}}
        ]
        _, pitches, _ = extract_feed(game_feed, 10, DAY)
        self.assertEqual((pitches[0]["event"], pitches[0]["code"]), ("home_run", "X"))
        play["result"] = {"eventType": "walk"}
        play["runners"][0]["details"]["playIndex"] = 2
        _, pitches, _ = extract_feed(game_feed, 10, DAY)
        self.assertEqual(pitches[0]["event"], "")


if __name__ == "__main__":
    unittest.main()
