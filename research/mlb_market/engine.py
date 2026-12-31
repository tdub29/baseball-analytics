"""Private, loopback-only ClickHouse instance. No credentials in static files."""

import http.client
import json
import secrets
import subprocess
import time
from argparse import ArgumentParser
from pathlib import Path
from urllib.parse import urlencode

NAME = "mlb-research-26"
IMAGE = "clickhouse/clickhouse-server:25.8-alpine@sha256:87e0a5b72f5465b18eacca7c76850e7ff551c9795c50e451f5646299e5e24146"
PORT = 18126


class Engine:
    def __init__(self, root):
        self.root = Path(root)
        self.password = (self.root / ".ch-password").read_text().strip()
        if not self.password:
            raise ValueError("Missing local ClickHouse password")

    def run(self, sql, payload=b"", **settings):
        conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=600)
        try:
            headers = {"X-ClickHouse-User": "baseball", "X-ClickHouse-Key": self.password}
            opts = {
                "query": sql,
                "max_threads": 4,
                "max_memory_usage": 6_000_000_000,
                "date_time_output_format": "iso",
                "output_format_json_quote_64bit_integers": 0,
                "wait_end_of_query": 1,
                **settings,
            }
            conn.request("POST", "/?" + urlencode(opts), body=payload, headers=headers)
            response = conn.getresponse()
            body = response.read()
            if response.status != 200:
                raise RuntimeError(body.decode(errors="replace")[:1200])
            return body
        finally:
            conn.close()

    def rows(self, sql, **params):
        return [json.loads(s) for s in self.run(sql + " FORMAT JSONEachRow", **params).splitlines()]

    def parquet(self, table, path):
        self.run(
            "INSERT INTO " + table + " FORMAT Parquet",
            path.read_bytes(),
            input_format_parquet_case_insensitive_column_matching=0,
            input_format_parquet_allow_missing_columns=0,
            max_insert_threads=2,
        )


def up(root):
    import os

    root.mkdir(parents=True, exist_ok=True)
    pw = root / ".ch-password"
    if not pw.exists():
        with pw.open("x") as f:
            f.write(secrets.token_urlsafe(32))
    running = subprocess.check_output(
        ["docker", "ps", "-a", "--filter", f"name=^/{NAME}$", "--format", "{{.Names}}"], text=True
    ).strip()
    if running == NAME:
        subprocess.run(["docker", "start", NAME], check=True)
    else:
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                NAME,
                "--memory",
                "8g",
                "--cpus",
                "5",
                "-v",
                NAME + ":/var/lib/clickhouse",
                "-p",
                f"127.0.0.1:{PORT}:8123",
                "-e",
                "CLICKHOUSE_USER=baseball",
                "-e",
                "CLICKHOUSE_PASSWORD",
                "-e",
                "CLICKHOUSE_DB=mlb",
                IMAGE,
            ],
            env={**os.environ, "CLICKHOUSE_PASSWORD": pw.read_text().strip()},
            check=True,
        )
    ch = Engine(root)
    for _ in range(45):
        try:
            print(ch.rows("SELECT version() as version"))
            return
        except (OSError, http.client.HTTPException, RuntimeError):
            time.sleep(1)
    raise RuntimeError(f"ClickHouse unavailable. Inspect docker logs {NAME}")


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("root", type=Path)
    up(parser.parse_args().root)
