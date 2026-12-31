# Pitch research notebooks

Training for the pitch models in the [hitter](../../apps/hitter/) and [pitcher](../../apps/pitcher/)
apps, along with scouting studies done for USD coaches. Part of
[baseball-analytics](../../README.md). The [model index](../../models/README.md) lists each model
file and where it came from.

## Model training

| Notebook | What it builds | Data |
|---|---|---|
| [`stuff_plus`](ncaa/stuff_plus.ipynb) | Stuff+ from velocity, spin, movement and release, retrained on college data using Thomas Nestico's [tjStuff+](https://github.com/tnestico/tjstuff_plus) design | College TrackMan, 2021 to 2024 |
| [`whiff`](ncaa/whiff.ipynb) | Whiff probability per pitch, and whiff rate from each pitcher's averages | College TrackMan, 2024 |
| [`ideal_locations`](ncaa/ideal_locations.ipynb) | Run value by pitch type and location, used for ideal targets | College TrackMan, 2024 |
| [`xslg_and_swing_value`](mlb/xslg_and_swing_value.ipynb) | Expected slugging and swing-or-take run value | MLB Statcast: 2024 for slugging, 2020 to 2024 for swing decisions |
| [`arm_angle`](mlb/arm_angle.ipynb) | Arm angle from release point, extension, height, velocity, spin, movement and plate location | MLB Statcast |
| [`shoulder_position`](mlb/shoulder_position.ipynb) | Shoulder position from release point | MLB Statcast arm angles |

## Scouting studies

| Notebook | Question |
|---|---|
| [`effective_velocity`](ncaa/effective_velocity.ipynb) | How do location and the previous pitch change how fast a pitch plays? |
| [`pitch_mix`](ncaa/pitch_mix.ipynb) | How does one pitch's usage relate to the run value of another? |
| [`pitch_usage`](ncaa/pitch_usage.ipynb) | Which pitch qualities go with heavier usage? |
| [`bunt_outcomes`](ncaa/bunt_outcomes.ipynb) | How often do bunts get down, and what are they worth in expected runs? |
| [`umpire_accuracy`](ncaa/umpire_accuracy.ipynb) | How often do called balls and strikes match the zone? |

## Reports and data preparation

| Notebook | Purpose |
|---|---|
| [`opposing_staff_report`](mlb/opposing_staff_report.ipynb) | Printable report on an opposing staff |
| [`post_game_pitcher_report`](mlb/post_game_pitcher_report.ipynb) | Report for each pitcher after an outing |
| [`transfer_portal_stuff_plus`](ncaa/transfer_portal_stuff_plus.ipynb), [`transfer_stats`](ncaa/transfer_stats.ipynb) | Stuff+ and combined stat lines for portal players |
| [`trumedia_app_integration`](mlb/trumedia_app_integration.ipynb), [`trumedia_report_draft`](mlb/trumedia_report_draft.ipynb) | Bring TruMedia data into the app models |
| [`hitter_app_prototype`](ncaa/hitter_app_prototype.ipynb), [`pitcher_app_prototype`](ncaa/pitcher_app_prototype.ipynb) | Early versions of the two apps |

## Reference

[`3d_wOBA`](mlb/3d_wOBA.ipynb) is [Kyle Bland's notebook](https://github.com/Blandalytics/3D_wOBA),
kept unmodified for reference ([MIT](../../THIRD-PARTY-NOTICES.md)). It adds spray angle to exit
velocity and launch angle in expected wOBA.

## Data

Outputs are stripped. Several notebooks read TruMedia or 6-4-3 exports. Most of those files are not
in this repo, so those notebooks need your own exports to run.
