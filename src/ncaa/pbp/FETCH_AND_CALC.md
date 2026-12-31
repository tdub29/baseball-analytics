# Fetching games and scoring the battles

Run every command from the repository root, after `pip install -e .`. There are two sources of
play-by-play.

## stats.ncaa.org, by game ID

Uses a real browser through [Playwright](setup_playwright.md), because the site blocks direct
requests.

```bash
python src/ncaa/pbp/fetch_multiple_ncaa_pbp.py --refresh 6536340 6536345 6536347
```

This adds the games to `real5_pbp_baseballr_style.csv` and `real5_selected_games.csv` in `data/pbp/`,
then scores every game there. IDs already in those files are skipped unless you pass `--refresh`, as
here.

To list USD's 2026 schedule with game IDs, use the R package `baseballr`:

```bash
Rscript src/ncaa/pbp/r_fetch_usd_schedule_2026.R
```

It writes `usd_2026_schedule.csv` in the folder it runs from.

## ncaa-api.henrygd.me, by date

A third-party API that needs no browser. The script steps backward one day at a time from
`--start-date` and keeps completed games only, since scheduled games have no plays yet.

```bash
python src/ncaa/pbp/pbp_battle_feasibility.py --team-short "San Diego" --year 2026 --start-date 2026-05-16 --max-days-back 120 --out-dir scratch
```

It writes files with the same two names in `scratch/battles/`. Copy them to `data/pbp/` to score
them.

| Request | Address |
|---|---|
| Games on a date | `https://ncaa-api.henrygd.me/scoreboard/baseball/d1/YYYY/MM/DD/all-conf` |
| Plays in a game | `https://ncaa-api.henrygd.me/game/{contest_id}/play-by-play` |

## Scoring

```bash
python src/ncaa/pbp/baseballr_battle_calc.py
```

Reads the two CSV files in `data/pbp/`, scores every game and writes
`data/pbp/validation/real5_battle_calc_output.txt`.
