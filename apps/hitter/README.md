# Hitter app

A Streamlit dashboard USD coaches use to review each hitter's contact, power and swing decisions
from TrackMan data. Part of [baseball-analytics](../../README.md). The staff's copy is deployed from
[hitterapp](https://github.com/tdub29/hitterapp).

![Hitter app: heatmaps, spray chart and hitter metrics](../../docs/demos/hitter-walkthrough.gif)

## What it shows

- **Heatmaps:** expected slugging, exit velocity, launch angle, contact rate and swing-decision
  value by zone location.
- **Spray chart:** batted-ball direction and distance, colored by exit velocity.
- **Pitch locations:** every pitch by result or by the value of the swing decision.
- **Hitter metrics:** exit velocity, barrel rate, swing, contact and zone rates, and decision grades
  on the 20-80 scale.
- **Zone summary:** results in the heart, shadow, chase and waste areas.
- **Rolling trends:** six-game averages for swing, chase, contact and exit velocity.

## Models

| File | Predicts | Inputs |
|---|---|---|
| `models/mlb_xslg.json` | Expected slugging on contact | Exit velocity, launch angle and their product |
| `models/mlb_swing_run_value.json` | Run value if the hitter swings | Pitch location and count |
| `models/mlb_take_run_value.json` | Run value if the hitter takes | Pitch location and count |

All three are XGBoost models trained on MLB Statcast in
[`xslg_and_swing_value.ipynb`](../../research/notebooks/mlb/xslg_and_swing_value.ipynb) and applied here to
college pitches. The files in `artifacts/` hold the league density grid used as a reference.

## Run it

From the repository root, in its own Python 3.10 or 3.11 environment:

```bash
pip install -e ".[hitter]"
cd apps/hitter
streamlit run streamlit_app.py
```

The app opens at `http://localhost:8501`. The first load can take a minute.

The app reads USD's fall 2025 TrackMan file, `apps/pitcher/data/raw/trackman_usd_fall_2025.csv`. To use
another export, change `file_path` in `streamlit_app.py`.

## Data columns

Names are matched without regard to case. Edit `rename_mapping` in `streamlit_app.py` if
yours differ.

| Group | Columns |
|---|---|
| Game | `GameDate`, `Inning`, `PaOfInning`, `Count` or `Balls` and `Strikes` |
| Players | `Batter`, `Pitcher`, `BatterSide`, `PitcherThrows` |
| Pitch | `PitchTypeFull` or `AutoPitchType`, `TaggedPitchType`, `Px`, `Pz` |
| Outcome | `PitchOutcome`, `PitchResult`, `PitchUID` |
| Contact | `ExitVelocity`, `LaunchAng`, `ExitDir`, `Dist` |

## Credit

Thomas Nestico, Kyle Bland and Max Bay published the model examples and code this app builds on.
Licensed under [Apache 2.0](LICENSE).
