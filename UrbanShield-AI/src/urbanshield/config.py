"""Configuration loading helpers."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "config" / "config.yaml"


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load the YAML configuration file.

    Parameters
    ----------
    path : optional path to a YAML file. Defaults to ``config/config.yaml``.
    """
    cfg_path = Path(path) if path else DEFAULT_CONFIG
    with open(cfg_path, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    return cfg


def output_dir(cfg: dict[str, Any], mode: str = "demo") -> Path:
    """Return (and create) the output directory for a pipeline mode."""
    out = REPO_ROOT / cfg["project"]["output_dir"] / mode
    out.mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(exist_ok=True)
    return out
