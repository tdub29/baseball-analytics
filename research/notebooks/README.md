# Pitch research notebooks

Training for the pitch models in the [hitter](../../apps/hitter/) and [pitcher](../../apps/pitcher/)
apps, along with scouting studies done for USD coaches. Part of
[baseball-analytics](../../README.md). The [model index](../../models/README.md) lists each model
file and where it came from.

## Model training

| Notebook | What it builds | Data |
|---|---|---|
| [`NCAA_Stuffplus`](ncaa/NCAA_Stuffplus.ipynb) | Stuff+ from velocity, spin, movement and release, retrained on college data using Thomas Nestico's [tjStuff+](https://github.com/tnestico/tjstuff_plus) design | College TrackMan, 2021 to 2024 |
| [`NCAA_WHIFF`](ncaa/NCAA_WHIFF.ipynb) | Whiff probability per pitch, and whiff rate from each pitcher's averages | College TrackMan, 2024 |
| [`ideallocations`](ncaa/ideallocations.ipynb) | Run value by pitch type and location, used for ideal targets | College TrackMan, 2024 |
| [`baseballmodels`](mlb/baseballmodels.ipynb) | Expected slugging and swing-or-take run value | MLB Statcast: 2024 for slugging, 2020 to 2024 for swing decisions |
| [`armangle`](mlb/armangle.ipynb) | Arm angle from release point, extension, height, velocity, spin, movement and plate location | MLB Statcast |
| [`predicting_shoulder_coord`](mlb/predicting_shoulder_coord.ipynb) | Shoulder position from release point | MLB Statcast arm angles |

## Scouting studies

| Notebook | Question |
|---|---|
| [`effectiveveloandotherpitchtopitchchanges`](ncaa/effectiveveloandotherpitchtopitchchanges.ipynb) | How do location and the previous pitch change how fast a pitch plays? |
| [`pitch_mix_effectiveness`](ncaa/pitch_mix_effectiveness.ipynb) | How does one pitch's usage relate to the run value of another? |
| [`pitchusage`](ncaa/pitchusage.ipynb) | Which pitch qualities go with heavier usage? |
| [`Bunt_outcome_research`](ncaa/Bunt_outcome_research.ipynb) | How often do bunts get down, and what are they worth in expected runs? |
| [`Umpire_Accuracy`](ncaa/Umpire_Accuracy.ipynb) | How often do called balls and strikes match the zone? |

## Reports and data preparation

| Notebook | Purpose |
|---|---|
| [`Pitcher_scouting_report`](mlb/Pitcher_scouting_report.ipynb) | Printable report on an opposing staff |
| [`Post_Game_Report_Generator`](mlb/Post_Game_Report_Generator.ipynb) | Report for each pitcher after an outing |
| [`transfer_portal_analysis`](ncaa/transfer_portal_analysis.ipynb), [`TRANSFERSTATS`](ncaa/TRANSFERSTATS.ipynb) | Stuff+ and combined stat lines for portal players |
| [`app_trumedia_integration`](mlb/app_trumedia_integration.ipynb), [`Trumediadev`](mlb/Trumediadev.ipynb) | Bring TruMedia data into the app models |
| [`hitterapp`](ncaa/hitterapp.ipynb), [`USD_baseball_app`](ncaa/USD_baseball_app.ipynb) | Early versions of the two apps |

## Reference

[`3d_wOBA`](mlb/3d_wOBA.ipynb) is [Kyle Bland's notebook](https://github.com/Blandalytics/3D_wOBA),
kept unmodified for reference ([MIT](../../THIRD-PARTY-NOTICES.md)). It adds spray angle to exit
velocity and launch angle in expected wOBA.

## Data

Outputs are stripped. Several notebooks read TruMedia or 6-4-3 exports. Most of those files are not
in this repo, so those notebooks need your own exports to run.
