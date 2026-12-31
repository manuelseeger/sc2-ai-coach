import glob
import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from io import BytesIO
from os.path import basename, getmtime, join
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import click
import climage
import numpy as np
from PIL import Image
from pydantic import BaseModel, Field, ValidationError
from pymongo.errors import PyMongoError
from rich.console import Console
from rich.live import Live
from rich.logging import RichHandler
from rich.table import Table
from rich.theme import Theme

from src.ai.utils import force_valid_json_string
from src.playeridentity import PlayerIdentityEnrichmentError
from src.runtime.playeridentity import build_player_identity_services
from src.runtime.settings import Config, get_config

if TYPE_CHECKING:
    from src.mapstats import Matchup
    from src.persistence.replay_store import PlayerInfo, ReplayStore
    from src.playeridentity import PlayerIdentityEnricher
    from src.replays.reader import ReplayReader
    from src.replays.types import Replay

custom_theme = Theme(
    {
        "on": "bold green",
        "off": "bold red",
    }
)

console = Console(theme=custom_theme)


@dataclass
class RepCliRuntime:
    settings: "Config"
    reader: "ReplayReader"
    replay_store: "ReplayStore"
    replay_model: type["Replay"]
    player_info_model: type["PlayerInfo"]
    player_identity_enricher: "PlayerIdentityEnricher"


def load_runtime_settings() -> "Config":
    return get_config()


def _configure_cli_logging(*, debug: bool) -> logging.Logger:
    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG if debug else logging.WARNING)

    if not any(
        getattr(handler, "_repcli_owned_handler", False) for handler in logger.handlers
    ):
        handler = RichHandler(show_time=False, rich_tracebacks=True)
        setattr(handler, "_repcli_owned_handler", True)
        logger.addHandler(handler)

    if not debug:
        logging.getLogger("sc2reader").setLevel(logging.CRITICAL)

    return logger


def _build_runtime() -> RepCliRuntime:
    settings = load_runtime_settings()

    from src.persistence.replay_store import PlayerInfo
    from src.persistence.runtime import build_persistence_services
    from src.replays.reader import ReplayReader
    from src.replays.types import Replay

    persistence = build_persistence_services(settings)
    player_identity = build_player_identity_services(
        settings,
        replay_store=persistence.replay_store,
    )

    return RepCliRuntime(
        settings=settings,
        reader=ReplayReader(settings=settings),
        replay_store=persistence.replay_store,
        replay_model=Replay,
        player_info_model=PlayerInfo,
        player_identity_enricher=player_identity.enricher,
    )


def _get_runtime(ctx) -> RepCliRuntime:
    runtime = ctx.obj.get("RUNTIME")
    if runtime is None:
        runtime = _build_runtime()
        ctx.obj["RUNTIME"] = runtime
    return runtime


def dformat(x):
    return datetime.fromtimestamp(x).strftime("%Y-%m-%d %H:%M:%S")


def _student_sync_enabled(ctx, command_add_student: bool = False) -> bool:
    return ctx.obj.get("ADD_STUDENT", False) or command_add_student


class Summary(BaseModel):
    def to_table(self):
        table = Table(title=self.__class__.__name__)
        table.add_column("Stat", justify="left", style="bold", no_wrap=True)
        table.add_column("Value", justify="left", style="cyan")
        for field_name, field_info in type(self).model_fields.items():
            if len(field_info.metadata) > 0 and field_info.metadata[0] is False:
                continue
            table.add_row(field_info.title, str(getattr(self, field_name)))

        return table


class ValidationSummary(Summary):
    valid_replays: int = Field(title="Valid replays", default=0)
    error_replays: int = Field(title="Erroneous replays", default=0)


class SyncSummary(Summary):
    afk_replays: int = Field(title="Replays with AFK players", default=0)
    instant_leave_replays: int = Field(title="Instant leave replays", default=0)
    deleted_replays: int = Field(title="Deleted replays", default=0)
    total_replays: int = Field(title="Total replays", default=0)
    players_added: int = Field(title="Players added", default=0)
    replays_added: int = Field(title="Replays added", default=0)
    portraits_added: int = Field(title="Portraits added", default=0)
    portraits_constructed: int = Field(title="Portraits constructed", default=0)
    filtered_replays: int = Field(title="Filtered replays", default=0)
    players: Annotated[list[str], False] = []


@click.group()
@click.option(
    "--clean",
    is_flag=True,
    default=False,
    help="Delete replays from instant-leave games",
)
@click.option(
    "--debug",
    is_flag=True,
    default=False,
    help="Print debug messages, including replay parser",
)
@click.option(
    "--simulation",
    is_flag=True,
    default=False,
    help="Run in simulation mode, don't actually insert to DB",
)
@click.option(
    "--verbose", "-v", is_flag=True, default=False, help="Print verbose output"
)
@click.option(
    "--add-student",
    is_flag=True,
    default=False,
    help="Create or update a player record for the configured student during replay imports",
)
@click.pass_context
def cli(ctx, clean, debug, simulation, verbose, add_student):
    ctx.ensure_object(dict)
    ctx.obj["CLEAN"] = clean
    ctx.obj["DEBUG"] = debug
    ctx.obj["SIMULATION"] = simulation
    ctx.obj["VERBOSE"] = verbose
    ctx.obj["ADD_STUDENT"] = add_student

    _configure_cli_logging(debug=debug)

    console.print("Debug mode is %s" % ("[on]on[/on]" if debug else "[off]off[/off]"))
    console.print("Clean mode is %s" % ("[on]on[/on]" if clean else "[off]off[/off]"))
    console.print(
        "Simulation mode is %s" % ("[on]on[/on]" if simulation else "[off]off[/off]")
    )
    console.print(
        "Verbose mode is %s" % ("[on]on[/on]" if verbose else "[off]off[/off]")
    )
    console.print(
        "Add student mode is %s" % ("[on]on[/on]" if add_student else "[off]off[/off]")
    )


@cli.command()
@click.pass_context
@click.option(
    "--from",
    "-f",
    "from_",
    help="Start date for replay search",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    default=str(date.today()),
    show_default=True,
)
@click.option(
    "--to",
    "-t",
    "to_",
    help="End date for replay search",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    default=str(date.today()),
    show_default=True,
)
@click.option(
    "-fR",
    "--from-most-recent",
    is_flag=True,
    help="Sync from the most recent replay in DB",
    default=False,
)
@click.option(
    "--add-student",
    is_flag=True,
    default=False,
    help="Create or update a player record for the configured student during this sync",
)
def sync(
    ctx, from_: datetime, to_: datetime, from_most_recent: bool, add_student: bool
):
    """Sync replays and players from replay folder to MongoDB"""
    ctx.obj["ADD_STUDENT"] = _student_sync_enabled(ctx, add_student)
    runtime = _get_runtime(ctx)
    settings = runtime.settings

    if from_most_recent:
        try:
            most_recent = runtime.replay_store.get_most_recent_for_player(
                settings.student.name
            )
            sync_from_date = most_recent.unix_timestamp
        except ValueError:
            sync_from_date = from_.timestamp()
            console.print(
                f":warning: No replays found in DB for {settings.student.name}, falling back to --from"
            )
    else:
        sync_from_date = from_.timestamp()

    sync_to_date = (to_ + timedelta(days=1)).timestamp()

    console.print(f"Syncing from {dformat(sync_from_date)} to {dformat(sync_to_date)}")
    list_of_files = glob.glob(join(settings.replay_folder, "*.SC2Replay"))
    list_of_files = [
        f
        for f in list_of_files
        if sync_from_date <= getmtime(f) and sync_to_date > getmtime(f)
    ]

    list_of_files.sort(key=getmtime)
    console.print(f"Found {len(list_of_files)} potential replays to sync")

    summary = _sync(list_of_files, ctx, runtime)

    console.print(summary.to_table())


def _sync(list_of_files, ctx, runtime: RepCliRuntime) -> SyncSummary:
    summary = SyncSummary()
    summary.total_replays = len(list_of_files)

    for file_path in list_of_files:
        replay_raw = runtime.reader.load_replay_raw(file_path)
        if runtime.reader.apply_filters(replay_raw):
            console.print(f"Adding {basename(file_path)}")
            replay = runtime.reader.to_typed_replay(replay_raw)

            syncreplay(ctx, replay, summary, runtime)
            syncplayer(ctx, replay, summary, runtime)
            if ctx.obj["ADD_STUDENT"]:
                syncstudent(ctx, replay, summary, runtime)
        else:
            console.print(f"Filtered {basename(file_path)}")
            summary.filtered_replays += 1
            if runtime.reader.is_archon_mode(replay_raw):
                console.print(
                    f":couple: Archon mode is not supported {basename(file_path)}"
                )
                continue
            if runtime.reader.is_instant_leave(replay_raw):
                summary.instant_leave_replays += 1
                if ctx.obj["CLEAN"]:
                    summary.deleted_replays += 1
                    os.remove(file_path)
                    console.print(f":litter_in_bin_sign: Deleted {basename(file_path)}")
                    continue
            if runtime.reader.has_afk_player(replay_raw):
                summary.afk_replays += 1
                if ctx.obj["CLEAN"]:
                    summary.deleted_replays += 1
                    os.remove(file_path)
                    console.print(f":litter_in_bin_sign: Deleted {basename(file_path)}")
                    continue
    return summary


@cli.command()
@click.option("--logfile", "-l", type=click.Path(), help="Log file for stack traces")
def validate(logfile):
    "Validate all replays in the DB. Shows replays in DB which can't be read"

    runtime = _get_runtime(click.get_current_context())
    summary = ValidationSummary()

    for replay in runtime.replay_store.find_many_dict(
        runtime.replay_model, raw_query={}
    ):
        console.print(f"Validating {basename(replay['filename'])}", end=" ")
        try:
            rep = runtime.replay_model(**replay)  # noqa: F841
            console.print(":white_heavy_check_mark:")
            summary.valid_replays += 1

        except ValidationError as e:
            console.print(":x:")
            console.print(f"ID: {replay['_id']}")
            if logfile:
                with open(logfile, "a") as f:
                    f.write(f"ID: {replay['_id']}\n")
                    f.write(f"{e}\n")
            else:
                console.print(e)
            summary.error_replays += 1

    console.print(summary.to_table())


def _stats_cells(matchups: list["Matchup"]) -> tuple[str, str]:
    wins = sum(m.wins for m in matchups)
    losses = sum(m.losses for m in matchups)
    if wins + losses == 0:
        return "-", ""
    winrate = wins / (wins + losses)
    color = "green" if winrate >= 0.5 else "red"
    return f"{wins}-{losses}", f"[{color}]{winrate:.0%}[/{color}]"


def _stats_table(today: dict[str, "Matchup"], season: dict[str, "Matchup"]) -> Table:
    table = Table(box=None, padding=(0, 1))
    table.add_column("", style="bold")
    table.add_column("Today", justify="right")
    table.add_column("", justify="right")
    table.add_column("Season", justify="right")
    table.add_column("", justify="right")

    for name in sorted(today.keys() | season.keys()):
        student_race, opponent_race = name.split("v", 1)
        table.add_row(
            f"{student_race[0]}v{opponent_race[0]}",
            *_stats_cells([today[name]] if name in today else []),
            *_stats_cells([season[name]] if name in season else []),
        )
    table.add_row(
        "Total",
        *_stats_cells(list(today.values())),
        *_stats_cells(list(season.values())),
        style="bold",
    )
    return table


@cli.command()
@click.option(
    "--watch", "-w", is_flag=True, default=False, help="Keep the stats on screen"
)
@click.option(
    "--interval",
    type=click.FloatRange(min=1),
    default=5,
    show_default=True,
    help="Seconds between updates with --watch",
)
@click.pass_context
def stats(ctx, watch: bool, interval: float):
    """Show today's and this season's win/loss stats by matchup"""
    from src.mapstats import get_matchup_totals, start_of_today

    runtime = _get_runtime(ctx)

    def render() -> Table:
        today, season = (
            get_matchup_totals(
                min_date=min_date,
                replay_store=runtime.replay_store,
                settings=runtime.settings,
            )
            for min_date in (start_of_today(), runtime.settings.season_start)
        )
        return _stats_table(today, season)

    if not watch:
        console.print(render())
        return

    try:
        with Live(render(), console=console, screen=True, auto_refresh=False) as live:
            while True:
                time.sleep(interval)
                try:
                    live.update(render(), refresh=True)
                except PyMongoError as e:
                    # Keep showing the last known stats until the DB is back
                    logging.getLogger(__name__).debug("Stats update failed: %s", e)
    except KeyboardInterrupt:
        pass


@cli.group()
@click.pass_context
def query(ctx):
    "Query the DB for replays and players"
    pass


@query.command()
@click.pass_context
@click.option("--query", "-q", type=str, prompt="MongoDB Query")
def players(ctx, query):
    """Query the DB for players"""
    runtime = _get_runtime(ctx)
    query = force_valid_json_string(query)
    query = json.loads(query)

    players = runtime.replay_store.db.find_many(
        runtime.player_info_model, raw_query=query
    )

    if not isinstance(players, list):
        console.print(f":x: Expected list of players, got {type(players).__name__}")
        return

    for player in players:
        console.print_json(str(player))
        if ctx.obj["VERBOSE"]:
            print_player_portrait(player)


@cli.command()
@click.pass_context
@click.argument("replay", type=click.Path(exists=False), required=True, nargs=-1)
@click.option(
    "--add-student",
    is_flag=True,
    default=False,
    help="Create or update a player record for the configured student during this import",
)
def add(ctx, replay, add_student):
    """Add one or more replays to the DB"""
    ctx.obj["ADD_STUDENT"] = _student_sync_enabled(ctx, add_student)
    runtime = _get_runtime(ctx)

    list_of_files = []

    if "*" in replay or "?" in replay:
        list_of_files = glob.glob(replay)
    elif isinstance(replay, tuple):
        list_of_files = [r for r in replay]
    else:
        list_of_files.append(replay)

    list_of_files = [Path(f).resolve() for f in list_of_files]

    if not list_of_files:
        console.print(f":x: No replays found for {replay}")
        return

    summary = _sync(list_of_files, ctx, runtime)

    console.print(summary.to_table())


@cli.command()
@click.pass_context
@click.argument("replay", type=click.Path(exists=True), required=True)
@click.option("--json", "-j", is_flag=True, default=False, help="Print in JSON")
def echo(ctx, replay, json):
    """Echo pretty-printed parsed replay data from a .SC2Replay file"""
    runtime = _get_runtime(ctx)
    rep = runtime.reader.load_replay(replay)
    if json:
        console.print_json(rep.default_projection_json())
    else:
        console.print(rep)


def print_player_portrait(player):
    portrait = player.portrait or player.portrait_constructed
    if portrait:
        img = Image.open(BytesIO(portrait)).resize((40, 40))
        arr = np.array(img)
        output = climage.convert_array(
            arr, is_unicode=True, is_256color=False, is_truecolor=True
        )
        print(output)


def syncplayer(ctx, replay, summary: SyncSummary, runtime: RepCliRuntime):
    opponent = replay.get_opponent_of(runtime.settings.student.name)

    if ctx.obj["SIMULATION"]:
        console.print(f"Simulation, would add {opponent.name} ({opponent.toon_handle})")
    else:
        try:
            player_info = runtime.player_identity_enricher.save_from_replay(replay)
            console.print(
                f":white_heavy_check_mark: {opponent.name} ({opponent.toon_handle}) added to DB from {replay}"
            )
            if player_info.toon_handle not in summary.players:
                summary.players.append(player_info.toon_handle)
                summary.players_added += 1
                summary.portraits_added += 1 if player_info.portrait else 0
                summary.portraits_constructed += (
                    1 if player_info.portrait_constructed else 0
                )
            if ctx.obj["VERBOSE"]:
                print_player_portrait(player_info)
        except PlayerIdentityEnrichmentError as exc:
            console.print(
                f":x: {opponent.name} ({opponent.toon_handle}) not added to DB: {exc}"
            )


def syncstudent(ctx, replay, summary: SyncSummary, runtime: RepCliRuntime):
    student = replay.get_player(runtime.settings.student.name)

    if ctx.obj["SIMULATION"]:
        console.print(f"Simulation, would add {student.name} ({student.toon_handle})")
        return

    try:
        player_info = runtime.player_identity_enricher.save_from_replay(
            replay, player_name=student.name
        )
        console.print(
            f":white_heavy_check_mark: {student.name} ({student.toon_handle}) added to DB from {replay}"
        )
        if player_info.toon_handle not in summary.players:
            summary.players.append(player_info.toon_handle)
            summary.players_added += 1
            summary.portraits_added += 1 if player_info.portrait else 0
            summary.portraits_constructed += (
                1 if player_info.portrait_constructed else 0
            )
        if ctx.obj["VERBOSE"]:
            print_player_portrait(player_info)
    except PlayerIdentityEnrichmentError as exc:
        console.print(
            f":x: {student.name} ({student.toon_handle}) not added to DB: {exc}"
        )


def syncreplay(ctx, replay, summary: SyncSummary, runtime: RepCliRuntime):
    if ctx.obj["SIMULATION"]:
        console.print(f"Simulation, would add {replay}")
    else:
        result = runtime.replay_store.upsert(replay)
        if result.acknowledged:
            console.print(f":white_heavy_check_mark: {replay} added to DB")
            summary.replays_added += 1
        else:
            console.print(f":x: {replay} not added to DB")


if __name__ == "__main__":
    try:
        cli(obj={})
    finally:
        pass
