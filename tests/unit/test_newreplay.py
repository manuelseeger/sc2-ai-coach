import importlib
import logging
from types import SimpleNamespace

import pytest

from src.playeridentity import PlayerIdentityEnrichmentError
from src.replays.types import Replay


@pytest.mark.parametrize("latest_timestamp", [None, 99], ids=["empty-db", "newer"])
def test_process_new_file_logs_and_continues_on_player_identity_enrichment_failure(
    mocker, runtime_settings, caplog, latest_timestamp
):
    newreplay = importlib.import_module("src.events.newreplay")

    replay = Replay.model_construct(id="a" * 64, unix_timestamp=100)
    reader = mocker.Mock()
    reader.load_replay_raw.return_value = SimpleNamespace(unix_timestamp=100)
    reader.apply_filters.return_value = True
    reader.to_typed_replay.return_value = replay
    mocker.patch.object(newreplay, "ReplayReader", return_value=reader)

    replay_store = mocker.Mock()
    replay_store.get_most_recent_replay.return_value = (
        None
        if latest_timestamp is None
        else Replay.model_construct(unix_timestamp=latest_timestamp)
    )
    replay_store.upsert.return_value = SimpleNamespace(acknowledged=True)
    signal_put = mocker.patch.object(newreplay.signal_queue, "put")

    player_identity_enricher = mocker.Mock()
    player_identity_enricher.save_from_replay.side_effect = (
        PlayerIdentityEnrichmentError(
            "Failed to persist player identity",
            opponent_name="KnownOpponent",
            toon_handle="2-S2-1-6861867",
        )
    )

    handler = newreplay.NewReplayHandler(
        replay_store=replay_store,
        player_identity_enricher=player_identity_enricher,
        settings=runtime_settings,
    )

    with caplog.at_level(logging.ERROR):
        handler.process_new_file("example.SC2Replay")

    replay_store.upsert.assert_called_once_with(replay)
    signal_put.assert_called_once()
    assert signal_put.call_args.args[0].replay is replay
    assert "Failed to persist player identity" in caplog.text
    assert "KnownOpponent" in caplog.text


@pytest.mark.parametrize("replay_timestamp", [99, 100], ids=["older", "same-time"])
def test_process_new_file_ignores_replay_no_newer_than_database(
    mocker, runtime_settings, replay_timestamp
):
    newreplay = importlib.import_module("src.events.newreplay")
    reader = mocker.Mock()
    reader.load_replay_raw.return_value = SimpleNamespace(
        unix_timestamp=replay_timestamp
    )
    mocker.patch.object(newreplay, "ReplayReader", return_value=reader)
    replay_store = mocker.Mock()
    replay_store.get_most_recent_replay.return_value = Replay.model_construct(
        unix_timestamp=100
    )
    player_identity_enricher = mocker.Mock()
    signal_put = mocker.patch.object(newreplay.signal_queue, "put")
    delete = mocker.patch.object(newreplay, "wait_for_delete")
    handler = newreplay.NewReplayHandler(
        replay_store=replay_store,
        player_identity_enricher=player_identity_enricher,
        settings=runtime_settings,
    )

    handler.process_new_file("example.SC2Replay")

    reader.apply_filters.assert_not_called()
    replay_store.upsert.assert_not_called()
    player_identity_enricher.save_from_replay.assert_not_called()
    signal_put.assert_not_called()
    delete.assert_not_called()
