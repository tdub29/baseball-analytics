# MLB game forecasting

Estimates each home team's chance of winning an MLB game from the batters, pitchers, bullpens and
defenses expected to play in it. Part of [baseball-analytics](../../../README.md).

The model is built on Retrosheet play-by-play from 2015 to 2025 and MLB's own feeds for 2026
(2,429 games and 183,304 plate appearances).

## How a forecast is made

```mermaid
flowchart LR
    H["Every plate appearance<br/>up to two days before"] --> R["Batter and pitcher rates<br/>by handedness"]
    S["Listed starters and<br/>posted batting orders"] --> M["Expected runs for<br/>each batter-pitcher matchup"]
    R --> M
    P["Ballpark"] --> M
    B["Reliever roles<br/>and recent workload"] --> M
    M --> W["Home-win probability<br/>refit every Monday"]
    D["Team defense and<br/>run margin"] --> W
```

1. **Rate each player.** Eight outcomes per plate appearance, from strikeout to home run, split by
   the opponent's throwing or batting hand. Recent games count more, and small samples are pulled
   toward the league average.
2. **Combine the matchup.** Batter, pitcher and league rates are combined with an odds-ratio
   (log5) formula and adjusted for the ballpark.
3. **Add up the game.** Expected runs are totaled separately for the starter's first two trips
   through the order, his later trips, and the bullpen, weighted by which relievers are rested.
4. **Convert to a win probability.** A logistic model adds team defense and run margin. It is
   refit each Monday on completed games only.

## What is in here

| Part | What it covers | Start with |
|---|---|---|
| Matchup model | The forecast above, from player rates to win probability | [`matchup.R`](matchup.R), [`matchup_build.R`](matchup_build.R), [`matchup_model.R`](matchup_model.R) |
| Daily forecasts | Pulls the day's listed starters and posted orders from MLB and forecasts games that have not started | [`pregame_today.R`](pregame_today.R), [guide](PREGAME.md) |
| Game simulator | Plays a game one plate appearance at a time, including base running, when the starter leaves and which reliever comes in | [`simulate.R`](simulate.R), [design](SIM-PLAN.md) |
| Recency study | How quickly old games should stop counting, by stat and by role | [`recency_study.R`](recency_study.R), [design](RECENCY-PLAN.md) |
| Reliability study | How many plate appearances each stat needs before it can be trusted | [`reliability.R`](reliability.R), [results](results/reliability.md) |
| MLB data warehouse | Typed, tested tables over the raw files, with a game crosswalk between Retrosheet and MLB | [`warehouse/`](warehouse/) |

![Reliability of strikeout, walk, home-run, BABIP and ground-ball rates by sample size, for hitters, starters and relievers](results/reliability-alpha-vs-n.png)

## Evaluation design

- **Past data only.** Player histories stop before the game being forecast. A
  [tamper test](results/leakage-tamper.md) of the 2017 to 2025 model shuffles every outcome from a
  cutoff date onward and checks that earlier features and forecasts do not change. Lineups in the
  scored tests are the first nine hitters who batted, which can differ from the posted order.
- **Metrics set in advance.** For studies with test seasons, the data split, metrics and
  decision rules are written in a plan file before those seasons are scored.
- **Locked tests.** The main test scripts refuse to rerun a scored season by default, and the 2026
  script checks file hashes before it starts.
- **Intervals by team-season.** Comparisons are paired game by game, with intervals that resample
  whole team-seasons.

The [research report](REPORT.md) has the results, and the [model card](MODEL-CARD.md) covers the data,
features, lineup timing, tests and limits.

## Run it

The offline tests need only R and the packages listed in [reproduce.sh](reproduce.sh), plus
`tidyr` and `tseries`:

```bash
Rscript research/r/tests/testthat.R
Rscript research/r/mlb/test_pregame.R
```

Forecasts need the raw data, which is not stored in this repo. [DATA.md](DATA.md) lists each
source and its terms, and [reproduce.sh](reproduce.sh) rebuilds the 2015 to 2025 backtest, recency,
matchup and totals results in order. With the data
and a finished replay in place:

```bash
Rscript --vanilla research/r/mlb/pregame_today.R              # today's games
Rscript --vanilla research/r/mlb/pregame_today.R 2026-07-10   # check a past date
```

Run it again once batting orders are posted. Until then it uses each club's last order against a
starter who throws with the same hand.

## Credit

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at www.retrosheet.org. Player identifiers come from the
Chadwick Bureau register (ODC-BY). MLB StatsAPI data is copyright MLB Advanced Media, L.P.
