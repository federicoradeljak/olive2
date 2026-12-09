"""Saving settings.json and pushing the saved values to the services that cache them."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from ..settings import AppConfig, OlivePaths, is_masked_secret, load_app_config, save_app_config

# Settings that reach the UI masked; a masked value sent back means "unchanged".
SECRET_FIELDS = (
    "hfToken",
    "speechmaticsApiKey",
    "assemblyaiApiKey",
    "museApiKey",
    "modalTokenSecret",
)

# Called with (previous, updated) after every save.
ConfigListener = Callable[[AppConfig, AppConfig], None]


class AppConfigService:
    def __init__(self, paths: OlivePaths) -> None:
        self.paths = paths
        self._listeners: list[ConfigListener] = []

    def get(self) -> AppConfig:
        return load_app_config(self.paths)

    def subscribe(self, listener: ConfigListener) -> None:
        self._listeners.append(listener)

    def update(self, patch: Mapping[str, Any]) -> AppConfig:
        """Merges ``patch`` over the stored settings, saves them, and notifies listeners."""
        current = self.get()
        merged = {**current.model_dump(), **patch}
        for field in SECRET_FIELDS:
            if field in patch and is_masked_secret(patch.get(field)):
                merged[field] = getattr(current, field)
        updated = save_app_config(merged, self.paths)
        for listener in self._listeners:
            listener(current, updated)
        return updated
