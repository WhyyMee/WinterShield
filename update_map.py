#!/usr/bin/env python3
"""Compatibility alias. This release also includes NGO requests."""
import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("update_requests.py")), run_name="__main__")
