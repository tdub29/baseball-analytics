# baseball-analytics

College scouting tools and MLB game forecasting, built by Trevor White
([@tdub29](https://github.com/tdub29), [twhite.dev](https://twhite.dev)).

[![CI](https://github.com/tdub29/baseball-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/tdub29/baseball-analytics/actions/workflows/ci.yml)

The college side is what the coaching staff at the University of San Diego, West Coast Conference
regular-season champions in 2024 and 2025, uses to scout: hitter and pitcher dashboards, a
transfer-portal board and a PDF report after each game. The MLB side turns eleven seasons of
play-by-play into a win probability for each game, using that day's listed starters and posted
batting orders.

![Hitter app: heatmaps, spray chart and hitter metrics](docs/demos/hitter-walkthrough.gif)

## Projects

Each project has its own README with the design, the files that matter and how to run it.

| Project | What it does | Built with |
|---|---|---|
| **College scouting** | | |
| [Hitter app](apps/hitter/) | Heatmaps, spray charts, expected slugging and swing decisions for each hitter | Streamlit, XGBoost, TrackMan |
| [Pitcher app](apps/pitcher/) | Stuff+, whiff probability, pitch movement, command and ideal locations for each pitcher | Streamlit, LightGBM, scikit-learn, TrackMan |
| [Transfer portal](src/ncaa/portal/) | Finds players entering the portal, matches them to their stats and grades them for the coaches' board | Python, SQLite, Supabase |
| [Game reports](src/ncaa/pbp/) | Turns NCAA play-by-play into the five "battles" coaches grade, with a PDF per game and season | Python, Playwright, Node |
| [Scouting warehouse](warehouse/) | Tested, incremental models of the pitch and season data, with a sample build that needs no credentials | dbt, DuckDB |
| **MLB** | | |
| [Game forecasting](research/r/mlb/) | Win probabilities from batter-pitcher matchups, bullpen availability and team defense, plus a plate-appearance simulator | R, data.table, Retrosheet, MLB StatsAPI |
| [Pitches and market prices](research/mlb_market/) | Lines up 2026 pitches with recorded Polymarket trades where they exist and charts any game locally | ClickHouse, DuckDB, Python |
| **Both levels** | | |
| [Pitch research notebooks](research/notebooks/) | Training for the pitch models, plus studies of arm angle, bunts, pitch mix and effective velocity | Python, scikit-learn, XGBoost, LightGBM |

The [model index](models/README.md) lists the ten shipped model files and where each came from. One
of them, `nestico_tjstuff_plus_mlb_2020_2023.joblib`, is Thomas Nestico's
[tjStuff+](https://github.com/tnestico/tjstuff_plus) model.

## How the pieces connect

```mermaid
flowchart LR
    TM["TrackMan pitches"] --> NB["Pitch research notebooks"]
    SC["MLB Statcast"] --> NB
    NB -->|"Stuff+, whiff, locations"| PA["Pitcher app"]
    NB -->|"xSLG, swing decisions"| HA["Hitter app"]
    NB --> TP["Transfer portal board"]
    SRC["Portal trackers, rosters, 6-4-3 stats"] --> TP
    TM --> WH["Scouting warehouse"]
    PBP["NCAA play-by-play"] --> GR["Game reports"]
    RS["Retrosheet, MLB StatsAPI"] --> GF["MLB game forecasting"]
    LIVE["Listed starters, posted orders"] --> GF
```

The pitch models come from two levels. Stuff+ and whiff models are trained on college
TrackMan data. The expected-slugging and swing-decision models are trained on MLB Statcast and
applied to college pitches in the hitter app.

## Selected work

**A tested warehouse anyone can build.** Eleven dbt models and 47 data tests cover pitch and season
stats, with an incremental table of one row per pitch and enforced column contracts. Continuous
integration builds all of it from sample data on every pull request ([warehouse](warehouse/)).

**Pitch-location value.** Run value by location for right- and left-handed hitters, from the
scouting tools built for USD coaches.

![Pitch-location run value for right- and left-handed hitters](docs/images/pitch-location-run-value.webp)

**How many plate appearances a stat needs.** The MLB forecasts pull each player toward the league
average, and this study measures how quickly each rate can be trusted. For 2015 to 2022, hitter
strikeout rate reaches 0.5 reliability at about 45 plate appearances and walk rate at about 110
([study](research/r/mlb/results/reliability.md)).

![Reliability of strikeout, walk, home-run, BABIP and ground-ball rates by sample size, for hitters, starters and relievers](research/r/mlb/results/reliability-alpha-vs-n.png)

**Transfer portal without the NCAA login.** The NCAA portal asks for a two-factor code from a coach
at each sign-in. The pipeline is designed to run from portal trackers and social posts without that
login and save it for contact details on the top targets
([design](docs/transfer-portal-pipeline.md)).

## Quick start

Build and test the warehouse from the sample data in this repo. It needs Python 3.10+ and no
credentials.

<a id="try-the-sample-dbt-warehouse"></a>

```bash
pip install -e ".[warehouse]"
cd warehouse
cp profiles.example.yml profiles.yml
dbt deps
dbt build --profiles-dir .
```

The build ends with `Completed successfully`.

Open one of the apps with Python 3.10 or 3.11. They pin different numpy versions, so give each its
own environment.

```bash
pip install -e ".[hitter]"
cd apps/hitter && streamlit run streamlit_app.py
```

Run the tests. None of them need the network.

```bash
pip install -e ".[scoring,dev]" && pytest -q
Rscript research/r/tests/testthat.R
```

The R tests need the packages listed in [`reproduce.sh`](research/r/mlb/reproduce.sh), plus `tidyr`
and `tseries`.

[Continuous integration](.github/workflows/ci.yml) runs the linter, both test suites and the full
sample warehouse build on every pull request.

## Repository layout

```
apps/hitter, apps/pitcher   the two dashboards and their model files
src/ncaa/portal             transfer-portal pipeline (command line: python -m ncaa.cli)
src/ncaa/pbp                play-by-play collection and game reports
warehouse                   dbt project over DuckDB
research/r/mlb              MLB game forecasting and simulation
research/mlb_market         MLB pitches and market prices in ClickHouse
research/notebooks          pitch model training and scouting studies
models                      index of trained models and where each came from
docs                        design notes, sample reports, images
tests, scripts, db          pipeline tests, data collection scripts, SQLite schema
```

## Data and credit

USD's TrackMan data, name and branding are used with permission. Full 6-4-3 Charts exports,
scraped rosters and the recruiting boards stay private. A 70-row 6-4-3 sample is included for the
warehouse build. NCAA play-by-play comes from public box scores.

The information used in the MLB work was obtained free of charge from and is copyrighted by
Retrosheet. Interested parties may contact Retrosheet at www.retrosheet.org. MLB StatsAPI data is
copyright MLB Advanced Media, L.P.

The two apps build on public examples from Thomas Nestico, Kyle Bland and Max Bay, and the Stuff+
models follow Nestico's tjStuff+ design. [Third-party notices](THIRD-PARTY-NOTICES.md) cover the
model file from Nestico and the notebook from Bland. The apps are licensed under
[Apache 2.0](apps/hitter/LICENSE).

## Related repositories

- [streamlit-app-1](https://github.com/tdub29/streamlit-app-1) and
  [hitterapp](https://github.com/tdub29/hitterapp) deploy the pitcher and hitter apps.
- [WanBattedBall](https://github.com/tdub29/WanBattedBall) is a CatBoost entry in Nick Wan's
  batted-ball competition on Kaggle.
- [Baseball-Analysis](https://github.com/tdub29/Baseball-Analysis) is the archived 2023 MLB
  pipeline that [research/r](research/r/) rebuilt.
