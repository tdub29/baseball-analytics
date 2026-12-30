"""Open the private explorer from a populated project data folder."""

import argparse
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

URL = "http://127.0.0.1:28376/"


def available():
    try:
        with urlopen(URL, timeout=3) as response:
            return b"2026 MLB Pitch" in response.read(2048)
    except (URLError, OSError):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if not (root / ".ch-password").is_file():
        raise SystemExit("This data directory has no initialized MLB archive.")
    if subprocess.run(
        ["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode:
        subprocess.run(["docker", "desktop", "start", "--timeout", "300"], check=True)
    from engine import Engine, up

    up(root)
    if not Engine(root).rows("SELECT count() n FROM mlb.timeline")[0]["n"]:
        raise SystemExit("Build the timeline before opening the explorer.")
    if not available():
        program = Path(__file__).resolve().with_name("serve.py")
        with (root / "explorer.log").open("a") as log:
            worker = subprocess.Popen(
                [sys.executable, str(program), str(root)],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        for _ in range(60):
            if worker.poll() is not None:
                raise SystemExit("The server could not start. See explorer.log.")
            if available():
                break
            time.sleep(0.5)
        else:
            raise SystemExit("The local server did not respond.")
    webbrowser.open(URL)


if __name__ == "__main__":
    main()
