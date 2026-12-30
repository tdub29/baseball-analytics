"""Compare identical warm queries. Recompute the complete timeline independently."""

import json
from argparse import ArgumentParser
from pathlib import Path
from statistics import median
from time import perf_counter

import duckdb
from engine import Engine

DUCK_PAIR = """
SELECT p.game_pk,p.seq,
  CASE WHEN p.start_ms-b.ms<=30000 THEN b.ms END AS before_ms,
  CASE WHEN a.ms-p.end_ms<=30000 THEN a.ms END AS after_ms,
  CASE WHEN p.start_ms-b.ms<=30000 THEN b.px END AS "before",
  CASE WHEN a.ms-p.end_ms<=30000 THEN a.px END AS "after"
FROM (SELECT * FROM pitches WHERE start_ms<=end_ms) p
ASOF LEFT JOIN bars b ON p.game_pk=b.game_pk AND p.start_ms>b.ms
ASOF LEFT JOIN bars a ON p.game_pk=a.game_pk AND p.end_ms<a.ms
"""

CHECKS = {
    "season": """SELECT count(*) AS pitches,
        count(before_ms) AS earlier,count(after_ms) AS later,
        sum(CASE WHEN before_ms IS NOT NULL AND after_ms IS NOT NULL THEN 1 ELSE 0 END) AS paired
        FROM {db}timeline""",
    "club and month": """SELECT game_pk,count(*) AS pitches,count(before_ms) AS earlier,
        count(after_ms) AS later FROM {db}timeline WHERE (home='NYY' OR away='NYY')
        AND date >= '2026-06-01' AND date < '2026-07-01' GROUP BY game_pk ORDER BY game_pk""",
    "one game": """SELECT seq,inning,start_ms,end_ms,before_ms,after_ms
        FROM {db}timeline WHERE game_pk=824006 ORDER BY seq""",
}


def verify(root):
    ch = Engine(root)
    db = duckdb.connect(config={"threads": 4, "memory_limit": "5GB"})
    for name in ("games", "pitches"):
        db.execute(
            f"CREATE TABLE {name} AS SELECT * FROM read_parquet(?)", [str(root / (name + ".parquet"))]
        )
    db.execute(
        """
       CREATE TABLE bars AS
       SELECT game_pk,CAST(timestamp AS BIGINT)*1000 AS ms,
          sum(token_amount*CASE WHEN right(nonusdc_side,1)=CAST(home_token AS VARCHAR)
              THEN price ELSE 1.0-price END)/sum(token_amount) AS px, count(*) AS fills
       FROM read_parquet(?) AS t JOIN games USING(market_id)
       WHERE token_amount>0 AND price>0 AND price<1 AND nonusdc_side IN ('token1','token2')
       GROUP BY 1,2 ORDER BY 1,2""",
        [str(root / "subset" / "*.parquet")],
    )
    db.execute(
        """CREATE TABLE timeline AS SELECT p.*,g.date,g.away,g.home,g.home_runs,g.away_runs,
        g.first_ms,g.reason,g.market_id,q.before_ms,q.after_ms,q."before",q."after"
        FROM pitches p INNER JOIN games g USING (game_pk)
        LEFT JOIN ("""
        + DUCK_PAIR
        + """) q USING (game_pk,seq) ORDER BY game_pk,seq"""
    )
    full = ch.run("SELECT game_pk,seq,before_ms,after_ms,before,after FROM mlb.timeline FORMAT Parquet")
    (root / "asof.parquet").write_bytes(full)
    count, mismatches = db.execute(
        """
        SELECT count(*), count(*) FILTER (WHERE l.seq IS NULL OR r.seq IS NULL OR
            l.before_ms IS DISTINCT FROM r.before_ms OR l.after_ms IS DISTINCT FROM r.after_ms OR
            (l."before" IS NULL)<>(r."before" IS NULL) OR (l."after" IS NULL)<>(r."after" IS NULL) OR
            abs(l."before"-r."before")>1e-10 OR abs(l."after"-r."after")>1e-10)
        FROM timeline l FULL JOIN read_parquet(?) r USING (game_pk,seq)""",
        [str(root / "asof.parquet")],
    ).fetchone()
    if mismatches or count != db.execute("SELECT count(*) FROM pitches").fetchone()[0]:
        raise ValueError(f"{mismatches} different pairs across {count} rows")
    bar_stats = db.execute("SELECT count(*),sum(fills) FROM bars").fetchone()
    ref = ch.rows("SELECT count() n,sum(fills) f FROM mlb.bars")[0]
    if bar_stats != (ref["n"], ref["f"]) or not ref["f"]:
        raise ValueError("Different or empty fill populations")
    coverage = json.loads((root / "coverage.json").read_text())
    window = db.execute("""SELECT count(distinct game_pk),count(*),
        count(*) FILTER (WHERE gap<=5000), count(*) FILTER (WHERE gap<=10000),
        count(*) FILTER (WHERE gap<=15000), count(*) FILTER (WHERE gap<=30000)
        FROM (SELECT *, CASE WHEN before_ms IS NOT NULL AND after_ms IS NOT NULL THEN
           greatest(start_ms-before_ms, after_ms-end_ms) END gap FROM timeline)
        WHERE start_ms<=end_ms AND market_id<>'' """).fetchone()
    if window != (
        coverage["games"],
        coverage["pitches"],
        *[coverage["counts"][str(i)] for i in (5, 10, 15, 30)],
    ):
        raise ValueError("Coverage disagreement")
    for event in ("home_run", "strikeout"):
        observed = db.execute(
            """SELECT count(*),count("after"-"before"),
                  avg(CASE WHEN half='Bottom' THEN "after"-"before" ELSE "before"-"after" END)*100
                  FROM timeline WHERE event=? AND market_id<>'' AND start_ms<=end_ms""",
            [event],
        ).fetchone()
        claimed = coverage["events"][event]
        if (
            observed[:2] != (claimed["total"], claimed["n"])
            or abs(observed[2] - claimed["mean_cents"]) > 1e-9
        ):
            raise ValueError("Event comparison mismatch")
    stats = {
        "rows": count,
        "mismatches": mismatches,
        "bars": ref["n"],
        "fills": ref["f"],
        "ClickHouse": ch.rows("SELECT version() v")[0]["v"],
        "DuckDB": duckdb.__version__,
        "queries": {},
    }
    for name, sql in CHECKS.items():
        calls = {
            "DuckDB": lambda: db.execute(sql.format(db="")).fetchall(),
            "ClickHouse": lambda: [
                tuple(x.values()) for x in ch.rows(sql.format(db="mlb."), use_query_cache=0)
            ],
        }
        results = {}
        elapsed = {k: [] for k in calls}
        for i in range(11):
            for key in list(calls)[:: 1 if i % 2 else -1]:
                start = perf_counter()
                results[key] = calls[key]()
                if i:
                    elapsed[key].append(round((perf_counter() - start) * 1000, 3))
            if not results["DuckDB"] or results["DuckDB"] != results["ClickHouse"]:
                raise ValueError(f"{name} output empty or different")
        stats["queries"][name] = {
            "samples_ms": elapsed,
            "n": len(results["DuckDB"]),
            "median_ms": {k: median(v) for k, v in elapsed.items()},
        }
    (root / "benchmark.json").write_text(json.dumps(stats, indent=2))
    print(stats)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("root", type=Path)
    verify(parser.parse_args().root)
