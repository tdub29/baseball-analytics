"""Read only selected column chunks of Wang & Li's pinned Parquet release."""

import argparse
import io
import subprocess
import time
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

BASE = "https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/resolve/v2026-12-24.1/2026-12-24/"
SIZE = {"trades": 51_989_341_624, "markets": 866_933_918}
ROWS = {"trades": 1_444_404_625, "markets": 6_676_020}
MARKETS = "id slug event_slug question answer1 answer2 end_date created_at outcome_prices".split()
TRADES = (
    "timestamp market_id price usd_amount token_amount maker_direction taker_direction nonusdc_side"
).split()


def fetch(path, name, spans):
    """Retry partial transfers. Fail closed on a server that ignores a Range."""
    path.mkdir(parents=True, exist_ok=True)
    todo = list(spans)
    for attempt in range(5):
        todo = [(a, b) for a, b in todo if not (path / str(a)).exists()]
        if not todo:
            return
        blocks = []
        for a, b in todo:
            blocks.append(
                f'url = "{BASE}{name}.parquet"\nrange = "{a}-{b - 1}"\n'
                f'output = "{a}.part"\nmax-filesize = {b - a}\n'
                "location\nfail\nsilent\nconnect-timeout = 12\nmax-time = 80\n"
                'write-out = "%{filename_effective} %{response_code} %header{content-range}\\n"\n'
            )
        r = subprocess.run(
            ["curl", "--parallel", "--parallel-max", "10", "--config", "-"],
            input="next\n".join(blocks),
            capture_output=True,
            text=True,
            cwd=path,
        )
        for a, b in todo:
            file = path / f"{a}.part"
            if (
                f"{a}.part 206 bytes {a}-{b - 1}/{SIZE[name]}" in r.stdout.splitlines()
                and file.exists()
                and file.stat().st_size == b - a
            ):
                file.replace(path / str(a))
        if all((path / str(a)).exists() for a, _ in todo):
            return
        print("Retrying missing ranges", r.returncode, r.stderr[:120], r.stdout[:100], flush=True)
        time.sleep(2**attempt)
    raise IOError(f"{name} ranges incomplete in {path}")


class Columns(io.RawIOBase):
    def __init__(self, root, name):
        self.name = name
        self.path = root / ("chunks-" + name)
        self.size = SIZE[name]
        self.pos = 0
        fetch(self.path, name, [(self.size - 8, self.size)])
        tail = (self.path / str(self.size - 8)).read_bytes()
        if tail[-4:] != b"PAR1":
            raise ValueError("Bad archive footer")
        self.off = self.size - 8 - int.from_bytes(tail[:4], "little")
        fetch(self.path, name, [(self.off, self.size)])
        self.footer = (self.path / str(self.off)).read_bytes()
        self.file = pq.ParquetFile(self, pre_buffer=False)
        if self.file.metadata.num_rows != ROWS[name]:
            raise ValueError("Unexpected archive row count")
        self.spans = {}

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = [0, self.pos, self.size][whence] + offset
        return self.pos

    def read(self, n=-1):
        p = self.pos
        end = self.size if n < 0 else min(self.size, p + n)
        if end == self.size or p >= self.off:
            data = bytes(max(0, self.off - p)) + self.footer[max(0, p - self.off) : end - self.off]
        else:
            a = self.spans[p]
            with (self.path / str(a)).open("rb") as f:
                f.seek(p - a)
                data = f.read(end - p)
        if len(data) != end - p:
            raise IOError("short Parquet read")
        self.pos = end
        return data

    def ranges(self, groups, fields):
        spans = []
        md = self.file.metadata
        for g in groups:
            row = md.row_group(g)
            for i in range(md.num_columns):
                c = row.column(i)
                if c.path_in_schema not in fields:
                    continue
                a = c.dictionary_page_offset or c.data_page_offset
                b = a + c.total_compressed_size
                if spans and spans[-1][1] == a:
                    spans[-1] = (spans[-1][0], b)
                else:
                    spans.append((a, b))
                self.spans[a] = spans[-1][0]
        return spans

    def read_groups(self, groups, fields):
        spans = self.ranges(groups, fields)
        fetch(self.path, self.name, spans)
        return self.file.read_row_groups(groups, columns=fields, use_threads=False)

    def clear(self, groups, fields):
        for a, _ in self.ranges(groups, fields):
            (self.path / str(a)).unlink(missing_ok=True)


def markets(root):
    reader = Columns(root, "markets")
    groups = range(reader.file.num_row_groups)
    data = reader.read_groups(groups, MARKETS)
    selected = data.filter(pc.match_substring_regex(data["event_slug"], r"^mlb-[a-z]+-[a-z]+-2026-"))
    pq.write_table(selected, root / "markets.parquet")
    print("2026 MLB markets", selected.num_rows, flush=True)
    reader.clear(groups, MARKETS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    markets(args.root)
    trades = Columns(args.root, "trades")
    spans = trades.ranges(range(trades.file.num_row_groups), TRADES)
    print(len(spans), "trade ranges,", sum(b - a for a, b in spans), "bytes")
