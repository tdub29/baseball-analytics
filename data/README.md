# Data files

What each data file holds. Names give the source or team first, then the subject, then the season.
Part of [baseball-analytics](../README.md). Trained models are listed in the
[model index](../models/README.md).

## Hitter app, in `apps/hitter/data/raw/`

| File | Holds |
|---|---|
| `trackman_usd_2024_25.csv` | TrackMan pitches, October 2024 to February 2025 |
| `trumedia_usd_hitting_2025.csv` | TruMedia, every pitch to USD hitters in the 2025 season |

## Pitcher app, in `apps/pitcher/data/raw/`

| File | Holds |
|---|---|
| `trackman_usd_fall_2025.csv` | TrackMan pitches, September to November 2025. Both apps read this file |
| `trumedia_usd_and_other_pitchers_2025.csv` | TruMedia pitches by USD's staff and 39 pitchers from other schools, 2025 season |
| `trumedia_other_school_pitchers_2025.csv` | The same 39 pitchers without USD |
| `trumedia_to_trackman_names.csv` | Matches pitcher names between the two systems |
| `usd_arm_angles_fall.csv` | Predicted arm angle for each USD pitcher |
| `run_value_by_event_and_count.csv` | Change in expected runs for each event in each count |
| `run_value_by_count.csv` | Run value and win percentage by count |
| `pitch_metric_percentiles.csv` | Strike, location, whiff and chase rates by percentile for each pitch type |

## Game reports, in `data/pbp/`

| File | Holds |
|---|---|
| `usd_2026_pbp_season.csv` | Every play in 51 games, February to May 2026. Feeds the season report |
| `usd_2026_pbp_working.csv` | The plays the scoring script reads and new games are added to |
| `usd_2026_games_working.csv` | The game list that goes with the working file |
| `usd_2026_schedule.csv` | 2026 schedule, with the NCAA ID for each game |
| `contest_{id}_pbp.csv` | One game's plays |
| `play_descriptions.csv` | Distinct play sentences used to build the text parser |
| `retrosheet_*.csv` | Lookup tables for Retrosheet codes |
| `validation/usd_2026_battles_season.txt` | Battle results for the season report |
| `validation/usd_2026_battles_working.txt` | Battle results from the last scoring run |

## Transfer portal, in `data/`

| File | Holds |
|---|---|
| `ncaa_baseball_schools.json` | NCAA schools and their IDs |
| `ncaa_exports/portal_schools.csv` | Schools to pull stats for |
| [`643_exports/`](643_exports/README.md) | Where to put your own 6-4-3 Charts exports |
