"""Saving settings through AppConfigService."""

from __future__ import annotations

from pathlib import Path

from olive.services.app_config import AppConfigService
from olive.settings import AppConfig, clear_app_config_cache, mask_secret, resolve_paths, save_app_config


def test_update_keeps_masked_secrets_and_notifies(tmp_path: Path) -> None:
    clear_app_config_cache()
    paths = resolve_paths({"OLIVE_CONFIG_DIR": str(tmp_path)})
    save_app_config({"speechmaticsApiKey": "sm-secret-1234"}, paths)
    service = AppConfigService(paths)
    seen: list[tuple[AppConfig, AppConfig]] = []
    service.subscribe(lambda previous, updated: seen.append((previous, updated)))

    updated = service.update(
        {"speechmaticsApiKey": mask_secret("sm-secret-1234"), "defaultSummaryLanguage": "es"}
    )

    assert updated.speechmaticsApiKey == "sm-secret-1234"
    assert updated.defaultSummaryLanguage == "es"
    assert [(p.defaultSummaryLanguage, u.defaultSummaryLanguage) for p, u in seen] == [("", "es")]
    clear_app_config_cache()
