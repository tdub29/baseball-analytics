"""Materialize second bars, then join each pitch to the nearest eligible blocks."""

import argparse
import json
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
from archive import Columns
from download import batches
from engine import Engine

GAMES = """game_pk UInt32,date Date,away String,home String,away_runs Int16,home_runs Int16,
first_ms Nullable(Int64),scheduled_ms Nullable(Int64),last_ms Nullable(Int64),
market_id String,home_token UInt8,reason String"""
PITCHES = """game_pk UInt32,seq UInt16,inning UInt8,half String,description String,
start_ms Nullable(Int64),end_ms Nullable(Int64),pitch_type String,mph Nullable(Float32),
batter String,pitcher String,event String,code String"""

# Market IDs and team direction are fixed by pregame metadata, never by eventual settlement.
BARS = """
SELECT game_pk, toInt64(timestamp)*1000 AS ms,
       sum(if((nonusdc_side='token1')=(home_token=1),price,1-price)*token_amount)
       / sum(token_amount) AS px, count() AS fills
FROM mlb.moneylines AS t
INNER JOIN (SELECT market_id,game_pk,home_token FROM mlb.games WHERE market_id!='') AS g
USING (market_id)
WHERE market_id IN (SELECT market_id FROM mlb.games WHERE market_id!='')
  AND price>0 AND price<1 AND token_amount>0
  AND nonusdc_side IN ('token1','token2')
GROUP BY game_pk,ms
"""

PREGAME = """
SELECT g.game_pk AS game_pk, min(b.ms) AS open_ms, argMin(b.px,b.ms) AS open_price,
       maxIfOrNull(b.ms,g.first_ms-b.ms<=30000) AS close_ms,
       argMaxIfOrNull(b.px,b.ms,g.first_ms-b.ms<=30000) AS close_price
FROM mlb.bars b INNER JOIN mlb.games g ON b.game_pk=g.game_pk
WHERE b.ms < g.first_ms GROUP BY g.game_pk
"""

PAIR = """
SELECT p.game_pk AS game_pk,p.seq AS seq,
       if(b.ms > 0 AND p.start_ms-b.ms<=30000,b.ms,NULL) AS before_ms,
       if(a.ms > 0 AND a.ms-p.end_ms<=30000,a.ms,NULL) AS after_ms,
       if(b.ms > 0 AND p.start_ms-b.ms<=30000,b.px,NULL) AS before,
       if(a.ms > 0 AND a.ms-p.end_ms<=30000,a.px,NULL) AS after
FROM (SELECT game_pk,seq,assumeNotNull(start_ms) AS start_ms,assumeNotNull(end_ms) AS end_ms
      FROM mlb.pitches WHERE start_ms IS NOT NULL AND end_ms IS NOT NULL AND end_ms>=start_ms) AS p
ASOF LEFT JOIN mlb.bars AS b ON p.game_pk=b.game_pk AND p.start_ms>b.ms
ASOF LEFT JOIN mlb.bars AS a ON p.game_pk=a.game_pk AND p.end_ms<a.ms
"""
TIMELINE = (
    """
SELECT p.game_pk AS game_pk,p.seq AS seq,p.inning,p.half,p.description,p.start_ms,p.end_ms,
       p.pitch_type,p.mph,p.batter,p.pitcher,p.event,p.code,
       g.date,g.away,g.home,g.home_runs,g.away_runs,g.first_ms,g.reason,g.market_id,
       q.before_ms,q.after_ms,q.before,q.after
FROM mlb.pitches AS p
INNER JOIN mlb.games AS g ON g.game_pk=p.game_pk
LEFT JOIN ("""
    + PAIR
    + """) AS q ON q.game_pk=p.game_pk AND q.seq=p.seq
"""
)

COVERAGE = """
SELECT count() AS pitches,uniqExact(game_pk) AS games,
       countIf(start_ms-before_ms<=5000 AND after_ms-end_ms<=5000) AS s5,
       countIf(start_ms-before_ms<=10000 AND after_ms-end_ms<=10000) AS s10,
       countIf(start_ms-before_ms<=15000 AND after_ms-end_ms<=15000) AS s15,
       countIf(before_ms IS NOT NULL AND after_ms IS NOT NULL) AS s30
FROM mlb.timeline
WHERE market_id!='' AND start_ms IS NOT NULL AND end_ms>=start_ms
"""


EVENTS = """
SELECT event, count() AS total, countIf(before_ms IS NOT NULL AND after_ms IS NOT NULL) AS n,
       avg(if(half='Top', -100.,100.)*(after-before)) AS mean_cents
FROM mlb.timeline
WHERE market_id!='' AND start_ms IS NOT NULL AND end_ms>=start_ms
  AND event IN ('home_run','strikeout')
GROUP BY event ORDER BY event
"""


def import_moneylines(db, root):
    records = json.loads((root / "subset.json").read_text())
    jobs = list(batches(Columns(root, "trades")))
    if set(records) != {str(g[0]) for g in jobs}:
        raise ValueError("Incomplete trade projection")
    db.run("""CREATE TABLE IF NOT EXISTS mlb.moneylines (
           timestamp UInt32, market_id String, price Float64, usd_amount Float64, token_amount Float64,
           maker_direction LowCardinality(String), taker_direction LowCardinality(String),
           nonusdc_side LowCardinality(String)) ENGINE=MergeTree
           PARTITION BY toYYYYMM(toDateTime(timestamp,'UTC')) ORDER BY (market_id,timestamp)""")
    if not db.rows("SELECT count() n FROM mlb.moneylines")[0]["n"]:
        con = duckdb.connect(config={"threads": 3})
        dest = root / "game-fills.parquet"
        con.execute(
            """COPY (SELECT * FROM read_parquet(?) ORDER BY market_id,timestamp)
                      TO ? (FORMAT parquet, COMPRESSION zstd)""",
            [str(root / "subset" / "*.parquet"), str(dest)],
        )
        db.parquet("mlb.moneylines", dest)
    if db.rows("SELECT count() n FROM mlb.moneylines")[0]["n"] != sum(records.values()):
        raise ValueError("Game fill count mismatch")


def build(root):
    db = Engine(root)
    import_moneylines(db, root)
    for table, fields, key in [("games", GAMES, "game_pk"), ("pitches", PITCHES, "game_pk,seq")]:
        path = root / f"{table}.parquet"
        db.run(f"CREATE TABLE IF NOT EXISTS mlb.{table} ({fields}) ENGINE=MergeTree ORDER BY ({key})")
        if not db.rows(f"SELECT count() n FROM mlb.{table}")[0]["n"]:
            db.parquet("mlb." + table, path)
        count = db.rows(f"SELECT count() n, uniqExact({key}) k FROM mlb.{table}")[0]
        if count["n"] != count["k"] or count["n"] != pq.read_metadata(path).num_rows:
            raise ValueError(table + " count or uniqueness failure")
    # The release is immutable. POPULATE runs only after all inserts are reconciled.
    db.run(
        """CREATE MATERIALIZED VIEW IF NOT EXISTS mlb.bars
              ENGINE=MergeTree ORDER BY (game_pk,ms) POPULATE AS """
        + BARS
    )
    db.run("CREATE VIEW IF NOT EXISTS mlb.pregame AS " + PREGAME)
    db.run(
        "CREATE TABLE IF NOT EXISTS mlb.timeline ENGINE=MergeTree ORDER BY (game_pk,seq) AS " + TIMELINE
    )
    n = db.rows("SELECT count() n,uniqExact(game_pk,seq) k FROM mlb.timeline")[0]
    if n["n"] != n["k"] or n["n"] != pq.read_metadata(root / "pitches.parquet").num_rows:
        raise ValueError("ASOF join lost or duplicated pitches")
    stats = db.rows(COVERAGE)[0]
    total = db.rows("SELECT count() n FROM mlb.games")[0]["n"]
    report = dict(
        games=stats["games"],
        total_games=total,
        pitches=stats["pitches"],
        counts={str(t): stats[f"s{t}"] for t in (5, 10, 15, 30)},
    )
    report["events"] = {x["event"]: x for x in db.rows(EVENTS)}
    (root / "coverage.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    build(parser.parse_args().root)
