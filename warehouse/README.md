# Scouting warehouse

A dbt project that turns pitch-level TrackMan data and 6-4-3 Charts season stats into tested tables
for scouting. Part of [baseball-analytics](../README.md).

Eleven models and 47 data tests run on DuckDB, which reads the CSV files directly, so a fresh clone
builds with no credentials. The warehouse rebuilds the cleaning and season-totals steps of the Python
scouting pipeline. That pipeline still runs the coaches' board, and [MIGRATION.md](MIGRATION.md) maps
each Python step to its dbt model.

## Tables

| Layer | What it does |
|---|---|
| Staging | Casts and cleans the raw exports: strips units such as `0.3"`, `%` and `°`, and types each column |
| Intermediate | Flags each pitch as a swing, whiff, strike, contact or in the zone |
| Dimensions and fact | Pitchers, pitch types and games around `fct_pitch`, an incremental table with one row per pitch |
| Season marts | Pitcher arsenal, pitcher season and hitter season totals |

```mermaid
flowchart LR
    subgraph sources [sources: read directly from CSV]
        TM[trackman.pitches<br/>pitch-level radar]
        P643[six_four_three.pitching<br/>per pitcher x pitch-type]
        H643[six_four_three.hitting<br/>per hitter overall]
    end

    subgraph staging
        STM[stg_trackman__pitches]
        SP[stg_643__pitch_arsenal]
        SH[stg_643__hitting]
    end

    subgraph intermediate
        INT[int_pitches__enriched<br/>swing/whiff/zone flags]
    end

    subgraph marts
        DP[dim_pitcher]
        DPT[dim_pitch_type]
        DG[dim_game]
        FCT[fct_pitch<br/>incremental, grain = 1 pitch]
        MARS[mart_pitcher_arsenal<br/>= rollup.py replacement]
        MPS[mart_pitcher_season]
        MHS[mart_hitter_season]
    end

    seed[(seed: pitch_type_map)] --> DPT

    TM --> STM --> INT
    P643 --> SP --> MARS
    H643 --> SH --> MHS
    INT --> FCT
    INT --> DP
    INT --> DG
    INT --> MPS
    FCT --> MPS

    MARS --> EXP[exposures:<br/>apps/pitcher, apps/hitter<br/>hot-board, PDF reports]
    MPS --> EXP
    MHS --> EXP
    FCT --> EXP
```

Stuff+, whiff and expected-slugging scoring stays in Python with the apps. The warehouse takes 6-4-3's
Stuff+, Location+ and xRV+ as inputs and averages them by pitches thrown. Coaches' notes are not a
source for any model.

## Build it

Needs Python 3.10 or later. From the repository root:

```bash
pip install -e ".[warehouse]"
cd warehouse
cp profiles.example.yml profiles.yml
dbt deps
dbt build --profiles-dir .
```

This builds every model and runs every test on the small files in `sample_data/`, and ends with
`Completed successfully`. To browse the lineage and column descriptions:

```bash
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir .
```

To build from full exports, point the three source variables at your files:

```bash
dbt build --profiles-dir . --full-refresh --vars '{
  "trackman_csv": "../apps/pitcher/data/raw/usd_baseball_TM_master_file.csv",
  "six43_pitching_csv": "../data/643_exports/pitching/pitchers_2025.csv",
  "six43_hitting_csv": "../data/643_exports/hitters_2025_overall.csv"
}'
```

## Data tests

- **Pitch speed:** a classified pitch must be released at 50 to 105 mph. On the full 2025 season this
  found four tracking errors under 50 mph that the Python averages had included. It warns on a few
  and fails the build above ten.
- **Matching pitchers:** every pitch must belong to a known pitcher.
- **Same answer as Python:** pitch-weighted Stuff+ is worked out a second way and must equal the
  season table. It was also checked against the original Python function on real USD pitchers.
- **Standard checks:** keys are unique and present, categories and ranges are valid, and tables join
  cleanly. Column contracts are enforced on the fact table and the dimensions.
