"""Serve the game chart and a fixed, read-only query surface on loopback."""

import argparse
import json
import mimetypes
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from engine import Engine

WEB = Path(__file__).resolve().with_name("web")
ASSETS = {
    "/" + f.relative_to(WEB).as_posix(): f
    for f in WEB.rglob("*")
    if f.is_file() and f.suffix in {".html", ".js", ".css", ".ttf", ".woff2", ".txt"}
}
ASSETS["/"] = WEB / "index.html"

GAMES = """
SELECT game_pk, date, home, away, home_runs, away_runs, first_ms, reason,
       count() AS pitches, countIf(isNotNull(before) AND isNotNull(after)) AS paired
FROM mlb.timeline
WHERE ({team:String}='' OR home={team:String} OR away={team:String})
  AND ({month:UInt8}=0 OR toMonth(date)={month:UInt8})
GROUP BY game_pk,date,home,away,home_runs,away_runs,first_ms,reason ORDER BY date DESC, first_ms DESC, game_pk
"""
GAME = """
SELECT seq, inning, half, description, pitch_type, mph, batter, pitcher, event, code,
       start_ms, end_ms, before_ms, after_ms, before, after
FROM mlb.timeline WHERE game_pk={game:UInt32} ORDER BY seq
"""


def query(engine, path, args):
    start = time.perf_counter()
    if path == "/api/games":
        team = args.get("team", [""])[0]
        month = args.get("month", [""])[0]
        if not re.fullmatch(r"[A-Z]{2,4}|", team) or not re.fullmatch(r"0?[1-9]|1[012]|", month):
            raise ValueError
        rows = {"games": engine.rows(GAMES, param_team=team, param_month=int(month or 0), readonly=1)}
    elif path == "/api/game":
        game = args.get("id", [""])[0]
        if not re.fullmatch(r"[0-9]{6}", game):
            raise ValueError
        rows = {"pitches": engine.rows(GAME, param_game=game, readonly=1)}
    else:
        raise KeyError
    rows["ms"] = round((time.perf_counter() - start) * 1000, 1)
    return rows


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, status, body, mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        port = self.server.server_port
        if (
            self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}
            or self.headers.get("Sec-Fetch-Site") == "cross-site"
        ):
            return self.send_bytes(403, b'{"error":"Loopback only"}')
        try:
            request = urlsplit(self.path)
            asset = ASSETS.get(request.path)
            if asset:
                return self.send_bytes(
                    200,
                    asset.read_bytes(),
                    mimetypes.guess_type(asset.name)[0] or "application/octet-stream",
                )
            result = query(self.server.engine, request.path, parse_qs(request.query, max_num_fields=3))
            self.send_bytes(200, json.dumps(result, allow_nan=False).encode())
        except ValueError:
            self.send_bytes(400, b'{"error":"Invalid filter"}')
        except KeyError:
            self.send_bytes(404, b'{"error":"Not found"}')
        except (RuntimeError, OSError):
            self.send_bytes(503, b'{"error":"Local ClickHouse unavailable"}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--port", type=int, default=28376)
    opt = parser.parse_args()
    ThreadingHTTPServer.allow_reuse_address = False
    ThreadingHTTPServer.allow_reuse_port = False
    server = ThreadingHTTPServer(("127.0.0.1", opt.port), Handler)
    server.engine = Engine(opt.root)
    print("http://127.0.0.1:%d/" % opt.port, flush=True)
    server.serve_forever()
