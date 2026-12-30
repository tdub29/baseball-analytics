"""Stage projected archives in restartable batches, prioritizing the regular season."""

import argparse
import shutil
import time
from pathlib import Path

from archive import TRADES, Columns, fetch

BATCH = 12


def batches(src):
    n = src.file.num_row_groups

    def season(i):
        stats = src.file.metadata.row_group(i).column(0).statistics
        return stats.min < 1791072000 and stats.max >= 1771113600

    groups = sorted(range(n), key=lambda i: not season(i))
    for i in range(0, n, BATCH):
        yield groups[i : i + BATCH]


def stage(src):
    path = src.path
    jobs = list(batches(src))
    for i in range(0, len(jobs), 4):
        items = []
        for g in jobs[i : i + 4]:
            if not (path / f"loaded-{g[0]}").exists():
                items += src.ranges(g, TRADES)
        if not items:
            continue
        if shutil.disk_usage(path).free < 7_000_000_000:
            raise OSError("Below 7 GB reserve. Finish pending inserts before resuming.")
        start = time.monotonic()
        fetch(path, "trades", items)
        print(
            f"{i + 1}-{min(i + 4, len(jobs))} of {len(jobs)} batches in {time.monotonic() - start:.1f}s",
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    stage(Columns(parser.parse_args().root, "trades"))
