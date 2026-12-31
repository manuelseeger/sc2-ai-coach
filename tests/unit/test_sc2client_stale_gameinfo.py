from src.lib.sc2client import GameInfo, Player, SC2Client, Screen, UIInfo

IN_GAME = UIInfo(activeScreens=set())
LOADING = UIInfo(activeScreens={Screen.loading})


def _gameinfo(opponent: str, is_replay: bool) -> GameInfo:
    return GameInfo(
        isReplay=is_replay,
        displayTime=300,
        players=[
            Player(id=1, name=opponent, race="Terr", result="Undecided"),
            Player(id=2, name="zatic", race="Zerg", result="Undecided"),
        ],
    )


def _client(settings, mocker, gameinfo, uiinfo) -> SC2Client:
    client = SC2Client(settings=settings)
    mocker.patch.object(client, "get_gameinfo", return_value=gameinfo)
    mocker.patch.object(client, "get_uiinfo", return_value=uiinfo)
    return client


def test_stale_gameinfo_during_loading_screen_is_not_ongoing(runtime_settings, mocker):
    """/game still reports the previous game while the new one is loading."""
    client = _client(
        runtime_settings, mocker, _gameinfo("PrevOpp", is_replay=False), LOADING
    )
    assert client.get_ongoing_gameinfo() is None


def test_replay_is_not_ongoing(runtime_settings, mocker):
    client = _client(
        runtime_settings, mocker, _gameinfo("PrevOpp", is_replay=True), IN_GAME
    )
    assert client.get_ongoing_gameinfo() is None


def test_live_game_is_ongoing(runtime_settings, mocker):
    gameinfo = _gameinfo("NewOpp", is_replay=False)
    client = _client(runtime_settings, mocker, gameinfo, IN_GAME)
    assert client.get_ongoing_gameinfo() is gameinfo


def test_not_ongoing_when_ui_unavailable(runtime_settings, mocker):
    client = _client(
        runtime_settings, mocker, _gameinfo("NewOpp", is_replay=False), None
    )
    assert client.get_ongoing_gameinfo() is None
