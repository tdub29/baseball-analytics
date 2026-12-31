# Game reports

Turns NCAA play-by-play into the five "battles" USD coaches grade, then into a PDF for each game and
one for the season. The 2026 season report covers 51 games. Part of
[baseball-analytics](../../../README.md).

See the [2026 season report](../../../docs/samples/season_battle_report.pdf) and a
[single-game report](../../../docs/samples/05-16-2026_LMU_6496438_Battle_report.pdf).

## The five battles

| Battle | Offense goal | Defense goal |
|---|---|---|
| 1. Leadoff runners | Leadoff runner on in 4 or more innings | Allow 3 or fewer |
| 2. Score them | Score in at least 67% of those innings | Strand at least 70% |
| 3. Total baserunners | 16 or more, and 24 or more combined total bases, extra bases, walks and hit batters | Allow 13 or fewer |
| 4. Clean defense | | No errors |
| 5. Free bases | More walks and hit batters than strikeouts | Allow 4 or fewer |

[`battle_logic.py`](battle_logic.py) holds the exact definitions.

## How it works

```mermaid
flowchart LR
    A["stats.ncaa.org or<br/>ncaa-api.henrygd.me"] --> B["Play-by-play table"]
    B --> C["Read each play's text:<br/>who reached, outs, bases, errors"]
    C --> D["Repair known scoring gaps<br/>and check batting sides"]
    D --> E["Score five battles per game"]
    E --> F["Game and season PDFs"]
```

NCAA play-by-play is written as sentences, so most of the work is reading them correctly.
[`baseballr_description_mappings.py`](baseballr_description_mappings.py) turns each sentence into
outs, bases and outcomes. [`pbp_batting_consistency_check.py`](pbp_batting_consistency_check.py)
flags plays credited to the wrong team, and leadoff results are compared with the NCAA's own
situational stats ([comparison](situational_vs_b1_batch.md)).

## Run it

From the repository root:

```bash
pip install -e . playwright beautifulsoup4 && playwright install chromium

# one game's play-by-play from stats.ncaa.org
python src/ncaa/pbp/ncaa_pbp_playwright.py https://stats.ncaa.org/contests/6496438/play_by_play -o game.csv

# score every game in data/pbp/real5_pbp_baseballr_style.csv
python src/ncaa/pbp/baseballr_battle_calc.py
```

The second command updates `data/pbp/real5_pbp_baseballr_style.csv` and writes the text report in
`data/pbp/validation/`. The [PDF step](../../../docs/samples/README.md) reads those two files.

Two test files run with `pytest -q`. Among the checks: every game in the table must be scored, and
scoring time must grow in line with the number of plays.

[Fetching notes](FETCH_AND_CALC.md) and [browser setup](setup_playwright.md) cover the data sources
in more depth.
