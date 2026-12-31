import logging
from enum import Enum
from time import sleep, time
from typing import List
from urllib.parse import urljoin

import httpx
from httpx import ConnectError
from pydantic import BaseModel
from pydantic_core import ValidationError

from src.runtime.settings import Config, get_config

from log import DEFAULT_LOGGER_NAME

log = logging.getLogger(f"{DEFAULT_LOGGER_NAME}.{__name__}")

# Module-level constant
NORMAL_MAP: dict = {
    "Terr": "Terran",
    "Prot": "Protoss",
    "Zerg": "Zerg",
    "random": "Random",
}


class Screen(str, Enum):
    loading = "ScreenLoading/ScreenLoading"
    score = "ScreenScore/ScreenScore"
    home = "ScreenHome/ScreenHome"
    background = "ScreenBackgroundSC2/ScreenBackgroundSC2"
    foreground = "ScreenForegroundSC2/ScreenForegroundSC2"
    navigation = "ScreenNavigationSC2/ScreenNavigationSC2"
    userprofile = "ScreenUserProfile/ScreenUserProfile"
    multiplayer = "ScreenMultiplayer/ScreenMultiplayer"
    single = "ScreenSingle/ScreenSingle"
    collection = "ScreenCollection/ScreenCollection"
    coopcampaign = "ScreenCoopCampaign/ScreenCoopCampaign"
    custom = "ScreenCustom/ScreenCustom"
    replay = "ScreenReplay/ScreenReplay"
    battlelobby = "ScreenBattleLobby/ScreenBattleLobby"


class Race(str, Enum):
    terran = "Terr"
    protoss = "Prot"
    zerg = "Zerg"
    random = "random"

    def normalize(self):
        return NORMAL_MAP.get(self.value)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, str):
            return self.value == other or self.normalize() == other
        else:
            return self == other

    def convert(self, other: Enum):
        return other[self.name]


class Result(str, Enum):
    win = "Victory"
    loss = "Defeat"
    undecided = "Undecided"
    tie = "Tie"


class Player(BaseModel):
    id: int
    name: str
    type: str = "user"
    race: Race
    result: Result


class GameInfo(BaseModel):
    """
    {
        isReplay: false,
        displayTime: 93,
        players: [
            {
                id: 1,
                name: "Owlrazum",
                type: "user",
                race: "Terr",
                result: "Undecided"
            },
            {
                id: 2,
                name: "zatic",
                type: "user",
                race: "Zerg",
                result: "Undecided"
            }
        ]
    }
    """

    isReplay: bool
    displayTime: float
    players: List[Player]

    def __eq__(self, other: object) -> bool:
        if isinstance(other, GameInfo):
            return (
                self.isReplay == other.isReplay
                and len(self.players) == len(other.players)
                and all(
                    self_player == other_player
                    for self_player, other_player in zip(self.players, other.players)
                )
            )
        else:
            return False

    def is_decided(self) -> bool:
        return (
            self.displayTime > 0
            and len(self.players) > 0
            and all(player.result != Result.undecided for player in self.players)
        )


class UIInfo(BaseModel):
    activeScreens: set[Screen]


class SC2Client:
    http_client: httpx.Client

    def __init__(
        self,
        http_client: httpx.Client = None,
        settings: Config | None = None,
    ):
        self.settings = settings or get_config()
        if http_client:
            self.http_client = http_client
        else:
            self.http_client = httpx.Client()

    def get_gameinfo(self) -> GameInfo:
        try:
            game = self._get_info("/game")
            gameinfo = GameInfo.model_validate_json(game)
            return gameinfo
        except ValidationError as e:
            log.warning(f"Invalid game data: {e}")
        return None

    def get_uiinfo(self) -> UIInfo:
        try:
            ui = self._get_info("/ui")
            uiinfo = UIInfo.model_validate_json(ui)
            return uiinfo
        except ValidationError as e:
            log.warning(f"Invalid UI data: {e}")
        return None

    def get_opponent(self, gameinfo=None) -> tuple[str, Race]:
        if gameinfo is None:
            gameinfo = self.get_gameinfo()
        if gameinfo:
            for player in gameinfo.players:
                if player.name != self.settings.student.name:
                    return player.name, player.race
        return (None, None)

    def _get_info(self, path) -> str:
        try:
            response = self.http_client.get(urljoin(self.settings.sc2_client_url, path))
            if response.status_code == 200:
                return response.text
        except ConnectError:
            log.warning("Could not connect to SC2 game client, is SC2 running?")
        return None

    def wait_for_gameinfo(
        self, timeout: int = 20, delay: float = 0.5, ongoing=False
    ) -> GameInfo | None:
        start_time = time()
        while time() - start_time < timeout:
            if ongoing:
                gameinfo = self.get_ongoing_gameinfo()
            else:
                gameinfo = self.get_gameinfo()
            if gameinfo and gameinfo.displayTime > 0:
                return gameinfo
            sleep(delay)
        return None

    def is_in_game(self) -> bool:
        """True when no UI screens are active, i.e. the game has finished loading."""
        uiinfo = self.get_uiinfo()
        return uiinfo is not None and len(uiinfo.activeScreens) == 0

    def get_ongoing_gameinfo(self) -> GameInfo:
        """Return gameinfo only for a live (non-replay), undecided game.

        While the loading screen of a new game shows, /game still reports the
        previous game or replay. Only trust /game once /ui shows we're in game.
        """
        gameinfo = self.get_gameinfo()
        if is_live_game(gameinfo) and self.is_in_game():
            return gameinfo
        return None


def is_live_game(gameinfo: GameInfo | None) -> bool:
    return bool(
        gameinfo
        and gameinfo.displayTime > 0
        and len(gameinfo.players) > 0
        and gameinfo.players[0].result == Result.undecided
        and not gameinfo.isReplay
    )


if __name__ == "__main__":
    print(GameInfo.model_json_schema())
