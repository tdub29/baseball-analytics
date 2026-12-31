# Replaying the 2026 M5 forecasts before first pitch

This replay asks how Trevor White's v2 matchup model compares with the
last recorded Polymarket home-win price before first pitch. The October
study used the first nine distinct hitters who eventually batted. A
substitute could therefore enter the forecast after the game began.
The day-ahead version still used the actual starting pitcher.

The replay projects both sides from earlier games. It preserves the M5
run components, team margin, defense, v2 shrinkage and weekly logistic
fit. It rebuilds training features under the same restrictions as 2026.
This is a retrospective comparison on a season whose outcomes were
already studied. The frozen October files remain available for replication.

## What enters a forecast

A target consists of a game key, date, clubs and park. Treat the whole
history of a game as available two calendar dates after completion. A
Monday refit uses results completed through Saturday. A Wednesday
forecast can use player histories through Monday. Retrosheet supplies
suspension dates. The 2026 completion date is the latest of the official
date, Eastern day of the final recorded play and recorded resumption.
Historical corrections and actual publication delays cannot be reconstructed
from these final archives.

Project a starter from the last six available starts using rest, with the
previous season's rotation as fallback. For each game started yesterday,
advance the rotation with a simulated pitcher. Only the count of prior-day
games is available from that day. The pitcher, plays and result remain
hidden. Both games of a doubleheader use the same rotation estimate.
Select the most recent eligible
game against that projected throwing hand, or the last eligible game if
the team has yet to face that hand. Its first nine distinct qualifying
hitters are a proxy for the next order. They need no target-game appearances.
This also means a doubleheader can have identical projections in both legs.
A suspended game that changed venues uses one game-level park adjustment
for team defense so errors are counted once. Player rates retain the
play-specific park. The 2015 and 2016 seasons supply the original run
weights. Weekly estimation uses completed labels from 2017 onward.

## Listed starters and opening batting orders

The projection above hides names that are public before first pitch. The
`listed` build supplies them for every season from 2016 to 2026 and changes
nothing else. The starter is the probable in MLB's schedule. It stays listed
when another pitcher takes the mound. The rotation projection fills the few
team-games with no listing, and no game is dropped. The order is the nine
starting hitters: Retrosheet's `start_l1` to `start_l9` through 2025 and
MLB's posted lineups in 2026. A substitute never enters.

The archives keep the last listing without its publication time. Results
are therefore conditional on the recorded names and describe a forecast
made at first pitch.

```powershell
$named = "data/mlb/pregame26/named"   # fresh folder holding the same market.csv
Rscript --vanilla research/r/mlb/pregame_build.R $named listed
Rscript --vanilla research/r/mlb/pregame_fit.R $named
Rscript --vanilla research/r/mlb/pregame_score.R $named
```

## Local reproduction

Start from the checkout with cached MLB data. Use R with data.table and
jsonlite, the [local archive](../../mlb_market/README.md) and its Python
environment. In PowerShell, choose a fresh private output folder for each
input snapshot. The commands below assume the data and scripts are in the
same checkout. Absolute script paths also work from the data checkout.

```powershell
$out = "data/mlb/pregame26"
python research/mlb_market/pregame.py data/mlb/clickhouse26 "$out/market.csv"
Rscript --vanilla research/r/mlb/test_pregame.R
Rscript --vanilla research/r/mlb/pregame_build.R $out
Rscript --vanilla research/r/mlb/pregame_fit.R $out
Rscript --vanilla research/r/mlb/pregame_score.R $out
```

Keep the output folder private. The builder reads only game keys and dates
from the market export. The scorer pairs the forecasts with the last
token-weighted second strictly before the first pitch, at most 30 seconds
old. A price can be missing even if a game had trades earlier in the day.
The comparison is conditional on the archive's existing linkage and a
fresh price. The observed block time can lag the trade.

Read `metrics.json` for the mean natural-log loss difference, M5 minus
Polymarket. Negative favors M5. The 95% interval resamples home clubs
1,000 times with seed 20261005. An interval containing zero leaves the
direction unresolved. Weekly resampling, Brier score, concentration,
calibration and the simpler models are diagnostics. The results measure
forecast accuracy only. No forecasts use order execution or payout data.

The information used here was obtained free of charge from and is
copyrighted by Retrosheet. Player identifiers use the Chadwick Bureau
register (ODC-BY). The local 2026 feeds are from MLB Advanced Media.
The market archive and research-use limits are in [the forward plan](FORWARD-PLAN.md).
