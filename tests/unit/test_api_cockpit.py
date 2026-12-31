from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routers import cockpit
from src.mapstats import Matchup


def _client(tmp_path) -> TestClient:
    app = FastAPI()
    app.state.settings = SimpleNamespace(season_start="season")
    app.state.persistence = SimpleNamespace(replay_store=None)
    app.include_router(cockpit.build_cockpit_router(log_dir=tmp_path))
    return TestClient(app)


def test_log_returns_last_lines(tmp_path):
    (tmp_path / "_obs_watcher.log").write_text("one\ntwo\nthrée\n", encoding="utf-8")

    response = _client(tmp_path).get("/api/cockpit/logs/coach?lines=2")

    assert response.json() == {"lines": ["two", "thrée"]}


def test_log_drops_the_line_cut_by_the_tail(tmp_path, monkeypatch):
    monkeypatch.setattr(cockpit, "TAIL_BYTES", 8)
    (tmp_path / "obs_client.log").write_bytes(b"a long line\nlast\n")

    response = _client(tmp_path).get("/api/cockpit/logs/obs")

    assert response.json() == {"lines": ["last"]}


def test_missing_log_is_empty_and_unknown_log_is_refused(tmp_path):
    client = _client(tmp_path)

    assert client.get("/api/cockpit/logs/coach").json() == {"lines": []}
    assert client.get("/api/cockpit/logs/secrets").status_code == 422


def test_stats_reports_today_and_season(tmp_path, monkeypatch):
    def totals(min_date, replay_store, settings):
        wins = 9 if min_date == "season" else 1
        return {"ZvP": Matchup(matchup="ZvP", totalGames=wins + 2, wins=wins, losses=2)}

    monkeypatch.setattr(cockpit, "get_matchup_totals", totals)

    response = _client(tmp_path).get("/api/cockpit/stats")

    assert response.json() == {
        "today": [{"matchup": "ZvP", "wins": 1, "losses": 2}],
        "season": [{"matchup": "ZvP", "wins": 9, "losses": 2}],
    }
