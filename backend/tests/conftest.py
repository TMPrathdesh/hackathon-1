"""Keep tests hermetic: never read the developer's real/synthetic data or trained models."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import settings


@pytest.fixture(autouse=True)
def isolated_data_dirs(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path_factory.mktemp("isolated")
    for name in ("raw", "synthetic", "models"):
        (root / name).mkdir(exist_ok=True)
    monkeypatch.setattr(settings, "raw_data_dir", str(root / "raw"))
    monkeypatch.setattr(settings, "synthetic_data_dir", str(root / "synthetic"))
    monkeypatch.setattr(settings, "models_dir", str(root / "models"))
    return root
