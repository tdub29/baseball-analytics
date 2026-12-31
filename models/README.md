# Model provenance

Ten trained artifacts ship with this repo. One is Thomas Nestico's, marked below. They stay next to the app that loads them
(`apps/hitter/models/`, `apps/pitcher/models/`) because both Streamlit apps resolve them by
relative path; moving them to a central `models/` tree would buy tidiness and cost a working
clone. This file is the index instead.

Each file was traced by searching the committed notebooks for its name. "Not saved in the notebook"
means the notebook covers that model but has no line that writes the file.

## Pitcher models, in `apps/pitcher/models/`

| Artifact | What it predicts | Trained in |
|---|---|---|
| `ncaa_stuff_plus_2024.joblib` | Stuff+ on the 2024 NCAA TrackMan season | `research/notebooks/ncaa/stuff_plus.ipynb`, not saved in the notebook (also used by `ideal_locations` and `effective_velocity`) |
| `ncaa_stuff_plus_all_seasons.joblib` | Stuff+ across all available NCAA seasons | `research/notebooks/ncaa/stuff_plus.ipynb` |
| `ncaa_whiff_by_pitch.joblib` | Whiff probability per pitch, NCAA | `research/notebooks/ncaa/whiff.ipynb`, not saved in the notebook |
| `ncaa_whiff_by_pitcher_average.joblib` | Whiff rate, trained on each pitcher's average for a pitch type | `research/notebooks/ncaa/whiff.ipynb` (`joblib.dump(group_model, ...)`) |
| `ncaa_run_value_by_location.joblib` | Run value conditioned on plate location | `research/notebooks/ncaa/ideal_locations.ipynb` |
| `nestico_tjstuff_plus_mlb_2020_2023.joblib` | tjStuff+ on MLB pitches, 2020-2023 | Not trained here. Thomas Nestico's [tjStuff+](https://github.com/tnestico/tjstuff_plus) model ([MIT](../THIRD-PARTY-NOTICES.md)), loaded by `research/notebooks/mlb/xslg_and_swing_value.ipynb` |
| `mlb_arm_angle.json` | Arm angle, from release point, extension, height, velocity, spin, movement and plate location | `research/notebooks/mlb/arm_angle.ipynb`, used by `post_game_pitcher_report.ipynb` |

## Hitter models, in `apps/hitter/models/`

| Artifact | What it predicts | Trained in |
|---|---|---|
| `mlb_xslg.json` | Expected slugging on contact | `research/notebooks/mlb/xslg_and_swing_value.ipynb` |
| `mlb_swing_run_value.json` | Run value given the batter swung | `research/notebooks/mlb/xslg_and_swing_value.ipynb` |
| `mlb_take_run_value.json` | Run value given the batter took | `research/notebooks/mlb/xslg_and_swing_value.ipynb` |

`trumedia_app_integration.ipynb` and `trumedia_report_draft.ipynb` load several of these rather than
training them; they are the integration layer, not the training run.

## Reading the two-level split

The Stuff+, whiff and plate-location models are trained on NCAA TrackMan. The xSLG and
swing-decision models come out of the MLB Statcast notebooks and are applied to NCAA TrackMan in
the hitter app.

## Models without a file here

`shoulder_position` saves `shoulder_loc.joblib`, which `opposing_staff_report` loads. That
file is not in this repo. Retraining it needs
`pitcher_arm_angles (5).csv`, a pitcher arm-angle file that is also not in this repo.
