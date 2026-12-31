# 2026 MLB pitches and Polymarket trades

Lines up a timeline of 714,483 pitches from the 2026 season with recorded Polymarket moneyline trades
within 30 seconds of each pitch.
Part of [baseball-analytics](../../README.md).

The local explorer uses ClickHouse to look up a game or filter by club and month. Select a pitch to see recorded home-team prices before and after it. The signed change is from the batting team's perspective, so a drop in the home contract counts as a rise for the visitors in the top half. The report plate summarizes the same observations for home runs and strikeouts.

## Measurement

The [timing definitions](../r/mlb/FORWARD-PLAN.md) precede the comparison. Each eligible observation is a pitch with valid start and end times in a linked MLB regular-season game. The event must terminate on that pitch. A team change of +1 cent means the price of its $1 contract rose by $0.01. The reported mean weights each paired pitch equally. Sample sizes count pitches with both blocks over all timed pitches of that type in mapped games.

Use only outright game markets with matching event and market slugs, ordered teams, original game date, pregame creation and identifiable outcome labels. Keep doubleheaders, resumed games and ambiguous records available as unlinked games. A slug can keep an old date after a postponement. Reject it when the archived end time minus seven days exactly matches a different scheduled game between those clubs. MLB results and settlement prices are audit inputs only.

The [Wang and Li release](https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/tree/v2026-12-24.1/2026-12-24) omits taker summaries. Each trade prices the token in `nonusdc_side`. Complement the away token and take the token-weighted mean of eligible fills per game and block second. Eligible fills have positive quantity, a recognized side and price strictly between 0 and 1. A pair uses the nearest strictly earlier block to pitch start and strictly later block to pitch end, each at most 30 seconds away. Keep unpaired sides missing. One block may appear in several windows. Chain time can lag order matching and another play can occur in a window. These changes describe the archive. They cannot establish reaction time, causality or an available execution price.

The frozen forecast reconstructs lineups from the first nine distinct hitters who batted. An early substitution can put a later decision into those features. The day-ahead variant uses the actual starter. This study does not score those predictions against pregame prices.

## Local build

For a separate historical comparison using only prior games to forecast the players,
see the [MLB pregame replay](../r/mlb/PREGAME.md). It needs this local database.

Use a private working directory outside the public checkout, a local Docker engine, Python 3.12 and curl with parallel byte-range support. This is an immutable release. Use a separate database and data directory if the inputs or definitions change. No MLB downloader is included. Supply the existing cached feeds and original frozen key file under the MLB data root. The optional plate export also needs the project's canonical `personal-site/_slides/render_sports.py` checkout and its fonts.

Run from this directory in PowerShell. Set `$mlb` to the local MLB data directory and `$work` to the private working directory.

```powershell
python -m pip install -r requirements.txt
python engine.py $work
python archive.py $work
python games.py "$mlb/raw/statsapi_feed/2026" "$mlb/matchup/predictions-v2-forward.csv" "$work/markets.parquet" $work
python download.py $work
python extract.py $work
python study.py $work
python benchmark.py $work
python plate.py --input "$work/coverage.json" --output "$work/report"
python load.py $work
python open.py $work
```

`download.py` retrieves eight projected columns by range, including the outcome side. No wallets, transaction hashes or asset IDs are requested. `extract.py` selects the 2026 MLB moneylines from the projected chunks. `study.py` creates the second bars, pregame view and one-row-per-pitch timeline. The explorer can run as soon as these are available. The longer `load.py` pass partitions the entire projected history by UTC month, orders it by market and time and releases each staged chunk after row reconciliation. An interrupted load checks the existing batch count before inserting again and stops on partial batches. Keep one writer per database. Retain the private data directory, including its password, with the Docker volume.

`benchmark.py` independently computes the joins in DuckDB, compares keys, timestamps, missing values, prices, counts and averages, and times identical result sets. One warmup precedes ten alternating timed runs. The measurement includes local HTTP and JSON for ClickHouse and in-process retrieval for DuckDB. Both query a materialized pitch timeline with four threads. These are local application timings, not an engine-wide throughput comparison.

```powershell
$env:MLB_LOCAL = $work
python -m unittest discover -v
python serve.py $work
```

The server listens only on [localhost](http://127.0.0.1:28376/). The explorer and archive are for personal research. Keep credentials, market records, game-level outputs and generated local files out of the public repository. Review the [Polymarket terms](https://polymarket.com/tos) and [MLB terms](https://www.mlb.com/official-information/terms-of-use) before any new collection or external distribution.

## Local query timings

The same materialized timeline held 714,483 pitches in both engines.
The following medians include result retrieval. The laptop was also
sorting the rest of the trade archive while these queries ran.

| Filter | DuckDB 2.0.1 | ClickHouse 25.8.33.6 |
|---|---:|---:|
| Season counts | 87.9 ms | 95.8 ms |
| Yankees games in June | 177.1 ms | 221.4 ms |
| One game, pitch and block times | 119.1 ms | 611.6 ms |

DuckDB was faster for all three local queries. The ClickHouse path
included a Docker network boundary and JSON decoding. These timings
do not measure concurrent agents or full-history scans.
