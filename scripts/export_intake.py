"""Run python -m scripts.export_intake before frontend generation."""
from pathlib import Path
import json
from fastapi import FastAPI
from backend.wintershield.intake import router


def render():
    api = FastAPI(title="WinterShield NGO intake",version="1.0.0")
    api.include_router(router)
    return json.dumps(api.openapi(), ensure_ascii=False, sort_keys=True, indent=2)+"\n"


if __name__=="__main__":
    (Path(__file__).resolve().parents[1]/"docs/intake.json").write_text(render())
