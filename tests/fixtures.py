import tomllib
from pathlib import Path


def defaults():
    root = Path(__file__).resolve().parents[1]
    cfg = tomllib.loads((root / "settings.toml").read_text(encoding="utf-8"))
    return cfg["finder"], {"keep": [], "block": []}
