"""Run from the repository root with python -m scripts.export_contract."""

import json
from pathlib import Path

from backend.wintershield.api import app

ROOT = Path(__file__).resolve().parents[1]


def render():
    return (
        json.dumps(app.openapi(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    (ROOT / "docs/openapi.json").write_text(render(), encoding="utf-8")
