"""Loads config/channel.yaml and the paths the pipeline uses."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "channel.yaml"
BRAIN_DIR = ROOT / "brain"
FONTS_DIR = ROOT / "assets" / "fonts"
OUT_DIR = ROOT / "out"


def load() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)
