"""Ingest a single pinned archive in restartable batches."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
from archive import ROWS, TRADES, Columns
from download import batches
from engine import IMAGE, NAME, Engine
from project import project

SCHEMA = """
CREATE TABLE IF NOT EXISTS mlb.trades (
    timestamp UInt32 CODEC(Delta, ZSTD(1)),
    market_id String CODEC(ZSTD(1)),
    price Float64 CODEC(ZSTD(1)),
    usd_amount Float64 CODEC(ZSTD(1)),
    token_amount Float64 CODEC(ZSTD(1)),
    maker_direction LowCardinality(String),
    taker_direction LowCardinality(String),
    nonusdc_side LowCardinality(String),
    batch UInt16
) ENGINE = MergeTree PARTITION BY toYYYYMM(toDateTime(timestamp, 'UTC'))
ORDER BY (market_id,timestamp)
"""


def load(root):
    ch = Engine(root)
    ch.run(SCHEMA)
    src = Columns(root, "trades")
    db = duckdb.connect(config={"threads": 3})
    db.execute(
        "CREATE TEMP TABLE wanted AS SELECT id FROM read_parquet(?) WHERE slug=event_slug",
        [str(root / "markets.parquet")],
    )
    dest = root / "moneylines"
    dest.mkdir(exist_ok=True)
    inserted = {
        r["batch"]: r["n"] for r in ch.rows("SELECT batch,count() n FROM mlb.trades GROUP BY batch")
    }
    tmp = root / "stage" / "projected.parquet"
    tmp.parent.mkdir(exist_ok=True)
    jobs = list(batches(src))
    for num, groups in enumerate(jobs):
        tick = time.monotonic()
        key = groups[0]
        n = sum(src.file.metadata.row_group(g).num_rows for g in groups)
        mark = src.path / f"loaded-{key}"
        subset = dest / f"mlb-{key}.parquet"
        if key in inserted and inserted[key] != n:
            raise RuntimeError(f"Partial insert detected for {key}. Reconcile before replay.")
        if inserted.get(key) == n and mark.exists() and subset.exists():
            continue
        spans = src.ranges(groups, TRADES)
        if not all((src.path / str(a)).exists() for a, _ in spans):
            raise RuntimeError(f"Ranges pending for {key}. Finish download.py and resume.")
        if shutil.disk_usage(root).free < 5_000_000_000:
            raise OSError("Below 5 GB workspace reserve")
        project(src, groups, tmp)
        out = subset.with_suffix(".partial")
        db.execute(
            """COPY (SELECT * FROM read_parquet(?) WHERE market_id IN (SELECT id FROM wanted))
                       TO ? (FORMAT parquet, COMPRESSION zstd)""",
            [str(tmp), str(out)],
        )
        out.replace(subset)
        if key not in inserted:
            sql = f"""INSERT INTO mlb.trades
                SELECT *, toUInt16({key}) FROM input('timestamp UInt64,market_id String,price Float64,
                 usd_amount Float64,token_amount Float64,maker_direction String,taker_direction String,
                 nonusdc_side String') FORMAT Parquet"""
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--network",
                    "container:" + NAME,
                    "--mount",
                    f"type=bind,src={tmp.parent.resolve()},dst=/incoming,readonly",
                    "-e",
                    "CLICKHOUSE_PASSWORD",
                    "--entrypoint",
                    "sh",
                    IMAGE,
                    "-c",
                    "exec clickhouse client --user baseball --max_threads 4 --max_insert_threads 1 "
                    '--query "$1" < /incoming/projected.parquet',
                    "loader",
                    sql,
                ],
                check=True,
                env={**os.environ, "CLICKHOUSE_PASSWORD": ch.password},
            )
        actual = ch.rows(f"SELECT count() n FROM mlb.trades WHERE batch={key}")[0]["n"]
        if actual != n:
            raise ValueError(f"Batch {key} expected {n} rows, found {actual}")
        mark.write_text(
            json.dumps(
                dict(
                    rows=n,
                    groups=groups,
                    sha256=hashlib.sha256(tmp.read_bytes()).hexdigest(),
                    mlb_rows=pq.read_metadata(subset).num_rows,
                )
            )
        )
        src.clear(groups, TRADES)
        tmp.unlink()
        print(
            f"{num + 1}/{len(jobs)} batch {key} rows {n} in {time.monotonic() - tick:.1f}s", flush=True
        )
    total = ch.rows("SELECT count() n FROM mlb.trades")[0]["n"]
    if total != ROWS["trades"]:
        raise ValueError("Archive count mismatch")
    print("Archive loaded", total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    load(parser.parse_args().root)
