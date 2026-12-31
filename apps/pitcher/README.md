# Pitcher app

A Streamlit dashboard USD coaches use for pitch design, command and usage from TrackMan data. Part
of [baseball-analytics](../../README.md). The staff's copy, which adds a pitch classifier, is
deployed from [streamlit-app-1](https://github.com/tdub29/streamlit-app-1).

![Pitcher app: pitch metrics, locations and movement profile](../../docs/demos/pitcher-walkthrough.gif)

## What it shows

- **Pitch metrics:** average velocity, movement, release and Stuff+ by pitch type.
- **Pitch locations:** separate plots against right- and left-handed hitters.
- **Movement:** break plots, with Stuff+ shown by color.
- **Release and command:** release points, and confidence ellipses of release angle.
- **Stuff+ over time:** trends by pitch type.
- **Tilt and ideal locations:** spin direction and the best target areas for each pitch.
- **Raw data:** the filtered TrackMan rows behind each view.

## Models

| File | Predicts |
|---|---|
| `models/ncaa_stuff_plus_all_seasons.joblib` | Stuff+, from velocity, movement, spin and release, following Thomas Nestico's [tjStuff+](https://github.com/tnestico/tjstuff_plus) design |
| `models/ncaa_whiff_by_pitcher_average.joblib` | Chance a swing misses |
| `models/ncaa_run_value_by_location.joblib` | Run value by pitch and location, used for ideal locations |

These three were trained on college TrackMan data in the
[research notebooks](../../research/notebooks/). The [model index](../../models/README.md) covers
every file in `models/`.

## Files

| File | Purpose |
|---|---|
| `streamlit_app.py` | The main dashboard |
| `streamlit_app_full.py` | A longer version with more views |
| `pitcher_reports.py` | Printed pitcher reports, using the percentile and run-value tables in `data/raw/` |

## Run it

From the repository root, in its own Python 3.10 or 3.11 environment:

```bash
pip install -e ".[pitcher]"
cd apps/pitcher
streamlit run streamlit_app.py
```

The app opens at `http://localhost:8501`.

The app reads its files from `data/raw/`. To use another export, change `TRACKMAN_PATH` in
`streamlit_app.py`. It needs pitcher, pitch type, date, plate location, velocity, movement and
release columns.

## Credit

Thomas Nestico, Kyle Bland and Max Bay published the model examples and code this app builds on.
Licensed under [Apache 2.0](LICENSE).
