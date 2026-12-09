#!/usr/bin/env python3
"""Repository convenience wrapper for the packaged TAV owned-paths guardrail hook."""

import os
import runpy
import sys
from pathlib import Path


def main() -> int:
    script = (
        Path(__file__).resolve().parents[1]
        / "skills/tav-workflow/scripts/check-owned-paths-hook.py"
    )
    if not script.is_file():
        mode = os.environ.get("TAV_OWNED_PATHS_MODE", "enforce").strip().lower()
        prefix = "[WARN] " if mode == "warn" else ""
        print(f"{prefix}[tav-owned-paths] Packaged hook script not found: {script}", file=sys.stderr)
        return 0 if mode == "warn" else 2
    runpy.run_path(str(script), run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
