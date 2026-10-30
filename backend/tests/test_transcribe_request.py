"""Typed transcribe requests shared by the HTTP route and the transcription service."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from cloud_transcription_helpers import FakeTranscriber, seed_cloud_meeting
from olive.app import create_app
from olive.db import create_db
from olive.schemas import TranscribeRequest
from olive.services.transcription import LocalTranscriptionDefaults, TranscriptionService

DEFAULTS = LocalTranscriptionDefaults(similarity_threshold=0.6, clustering_threshold=0.7, model_id="m-local")


def _service(tmp_path: Path) -> tuple[TranscriptionService, list[dict[str, Any]]]:
    handle = create_db(":memory:")
    meetings_dir = str(tmp_path / "meetings")
    seed_cloud_meeting(handle.engine, meetings_dir, "m1")
    fake = FakeTranscriber()
    svc = TranscriptionService(
        {"cloudTranscribers": {"assemblyai": fake}, "cloudSpeakerIdentifier": lambda *_args: None},
        db=handle.engine,
        meetings_dir=meetings_dir,
        default_provider="assemblyai",
        local_defaults=lambda: DEFAULTS,
    )
    return svc, fake.options


def test_transcribe_request_keeps_only_set_fields() -> None:
    req = TranscribeRequest.model_validate({"provider": "local", "force": True, "stream": True})
    assert req.to_options() == {"provider": "local", "force": True}


async def test_every_caller_gets_settings_defaults_unless_overridden(tmp_path: Path) -> None:
    svc, seen = _service(tmp_path)
    await svc.transcribe_meeting("m1", TranscribeRequest(force=True))
    await svc.transcribe_meeting(
        "m1", TranscribeRequest(force=True, similarityThreshold=0.3, modelId="m-req")
    )
    # Plaud and ingest still pass option dicts; they get the same defaults.
    await svc.transcribe_meeting("m1", {"force": True, "modelId": None})
    assert [(o["similarityThreshold"], o["clusteringThreshold"], o["modelId"]) for o in seen] == [
        (0.6, 0.7, "m-local"),
        (0.3, 0.7, "m-req"),
        (0.6, 0.7, "m-local"),
    ]


async def test_transcribe_forwards_progress_to_on_progress(tmp_path: Path) -> None:
    svc, _seen = _service(tmp_path)
    updates: list[str] = []
    await svc.transcribe_meeting(
        "m1", TranscribeRequest(force=True), on_progress=lambda update: updates.append(update.stage)
    )
    assert updates and updates[-1] == "done"


def test_transcribe_route_rejects_mistyped_options(tmp_path: Path) -> None:
    handle = create_db(":memory:")
    client = TestClient(create_app({"db": handle.engine, "configDir": str(tmp_path)}))
    res = client.post("/api/meetings/m1/transcribe", json={"additionalVocab": "Plaud"})
    assert res.status_code == 400
    handle.engine.dispose()
