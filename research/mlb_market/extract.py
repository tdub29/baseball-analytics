"""Read the MLB game moneyline slice without waiting for unrelated markets to sort."""

import json
import shutil
from argparse import ArgumentParser
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
from archive import Columns
from download import batches
from project import project


def extract(root):
    src = Columns(root, "trades")
    target = root / "subset"
    target.mkdir(exist_ok=True)
    db = duckdb.connect(config={"threads": 4})
    db.execute(
        """CREATE TEMP TABLE wanted AS SELECT id FROM read_parquet(?)
                  WHERE slug=event_slug""",
        [str(root / "markets.parquet")],
    )
    jobs = list(batches(src))
    counts = {}
    for i, g in enumerate(jobs):
        key = g[0]
        chunk = f"mlb-{key}.parquet"
        output = target / chunk
        if not output.exists():
            ready = root / "moneylines" / chunk
            tmp = output.with_suffix(".partial")
            if ready.exists():
                shutil.copyfile(ready, tmp)
            else:
                projected = root / "mlb-source.parquet"
                project(src, g, projected)
                db.execute(
                    """COPY (SELECT * FROM read_parquet(?) WHERE market_id IN
                             (SELECT id FROM wanted)) TO ? (FORMAT parquet, COMPRESSION zstd)""",
                    [str(projected), str(tmp)],
                )
                projected.unlink()
            tmp.replace(output)
        counts[key] = pq.read_metadata(output).num_rows
        if (i + 1) % 5 == 0:
            print("MLB projections", i + 1, len(jobs), sum(counts.values()), flush=True)
    (root / "subset.json").write_text(json.dumps(counts, indent=2))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("root", type=Path)
    extract(parser.parse_args().root)
