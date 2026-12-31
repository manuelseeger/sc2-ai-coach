from __future__ import annotations

from src.replays.types import Replay


def test_matchups_by_map_aggregates_seeded_replays_in_fresh_container(
    seeded_replay_mongo_container,
):
    from src.mapstats import MatchupsByMap, _configure_matchups_pipeline

    runtime_settings = seeded_replay_mongo_container.settings
    replay_store = seeded_replay_mongo_container.replay_store
    seeded_replays = seeded_replay_mongo_container.seeded_replays
    _configure_matchups_pipeline(runtime_settings)

    expected_maps = sorted(
        {
            replay.map_name
            for replay in seeded_replays
            if any(
                player.name == runtime_settings.student.name
                for player in replay.players
            )
            and replay.get_player(runtime_settings.student.name).play_race
            == runtime_settings.student.race
        }
    )

    assert expected_maps

    for map_name in expected_maps:
        maps: list[MatchupsByMap] = replay_store.db.find_many(
            Model=MatchupsByMap,
            query=Replay.map_name == map_name,
        )

        assert len(maps) == 1, map_name
        assert maps[0].map == map_name
        assert maps[0].matchups, map_name


def test_get_matchup_totals_sums_matchups_across_maps(mocker):
    from src import mapstats
    from src.mapstats import Matchup, MatchupsByMap

    def matchup(name, wins, losses):
        return Matchup(matchup=name, totalGames=wins + losses, wins=wins, losses=losses)

    mocker.patch.object(
        mapstats,
        "list_map_stats",
        return_value=[
            MatchupsByMap(
                map="A",
                matchups=[matchup("ZergvTerran", 2, 1), matchup("ZergvZerg", 1, 0)],
            ),
            MatchupsByMap(map="B", matchups=[matchup("ZergvTerran", 1, 3)]),
        ],
    )

    totals = mapstats.get_matchup_totals()

    assert (totals["ZergvTerran"].wins, totals["ZergvTerran"].losses) == (3, 4)
    assert totals["ZergvTerran"].totalGames == 7
    assert (totals["ZergvZerg"].wins, totals["ZergvZerg"].losses) == (1, 0)


def test_start_of_today_is_timezone_aware_local_midnight():
    from src.mapstats import start_of_today

    midnight = start_of_today()

    assert midnight.tzinfo is not None
    assert (midnight.hour, midnight.minute, midnight.second) == (0, 0, 0)
