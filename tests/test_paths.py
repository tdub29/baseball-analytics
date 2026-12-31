"""Every module-level ROOT must be the repo root, not src/ (pure; no network)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import ncaa.cli as cli  # noqa: E402
from ncaa.portal import board, config, db, geo, stealth, trackman  # noqa: E402
from ncaa.portal.sources import perfectgame_bio, sidearm_bio  # noqa: E402


@pytest.mark.parametrize("mod", [
    cli, board, config, db, geo, stealth, trackman, perfectgame_bio, sidearm_bio,
], ids=lambda m: m.__name__)
def test_root_is_repo_root(mod):
    assert mod.ROOT == ROOT
    assert (mod.ROOT / "pyproject.toml").exists()


def test_cli_finds_its_scripts():
    assert (cli.ROOT / "scripts" / "init_db.py").exists()
    assert (cli.ROOT / "scripts" / "import_excel.py").exists()


def test_trackman_defaults_point_at_the_apps(monkeypatch):
    seen = {}
    monkeypatch.setattr(trackman, "Resolver", lambda con: None)
    monkeypatch.setattr(trackman, "load_trackman", lambda p: seen.setdefault("csv", p) and [])

    def score(name):
        def stop(df, models):
            seen[name] = models
            raise RuntimeError("stop before scoring")
        return stop

    monkeypatch.setattr(trackman, "score_pitching", score("pit"))
    monkeypatch.setattr(trackman, "score_hitting", score("hit"))
    con = type("Con", (), {"commit": lambda self: None})()
    trackman.enrich_from_trackman(con, {"enrichment": {"trackman": {"enabled": True}}})
    assert Path(seen["csv"]).is_file()
    assert (seen["hit"] / "mlb_xslg.json").is_file()
    assert (seen["pit"] / "ncaa_stuff_plus_all_seasons.joblib").is_file()
