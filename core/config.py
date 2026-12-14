"""Loads config.yaml, finds folders and programs, and checks the API key.

Everything else imports from here so paths are worked out in one place.
"""
import os
import shutil
import sys
from pathlib import Path

import yaml

# The VideoPipeline folder (the folder that contains pipeline.py).
ROOT = Path(__file__).resolve().parent.parent

API_KEY_NAME = "ANTHROPIC_API_KEY"

# Every folder from SPEC section 3 that must exist.
REQUIRED_DIRS = [
    "styles", "fonts", "animator", "animate/in", "animate/out",
    "1_inbox", "2_processing", "3_output", "4_archive", "failed",
    "tests/sample_job",
]


def load_yaml(path: Path) -> dict:
    """Read a YAML file into a dict (empty file -> empty dict)."""
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config() -> dict:
    """Read the global config.yaml."""
    return load_yaml(ROOT / "config.yaml")


def folder(cfg: dict, key: str) -> Path:
    """Full path of one of the folders named under `paths:` in config.yaml."""
    return ROOT / cfg["paths"][key]


def find_tool(cfg: dict, name: str) -> Path | None:
    """Find a program (ffmpeg, tesseract...) from config.yaml `tools:`.

    Returns its full path, or None if it isn't installed / not on PATH.
    """
    wanted = str(cfg.get("tools", {}).get(name, name))
    found = shutil.which(wanted)
    if found:
        return Path(found)
    # Tesseract's Windows installer doesn't add itself to PATH, so look in
    # the usual install folders too.
    if name == "tesseract" and sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.environ.get("LOCALAPPDATA")):
            if base:
                candidate = Path(base) / "Tesseract-OCR" / "tesseract.exe"
                if candidate.exists():
                    return candidate
                candidate = Path(base) / "Programs" / "Tesseract-OCR" / "tesseract.exe"
                if candidate.exists():
                    return candidate
    return None


def api_key_is_set() -> bool:
    """True if the Anthropic key is available. Never returns or prints the key."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    return bool(os.environ.get(API_KEY_NAME, "").strip())
