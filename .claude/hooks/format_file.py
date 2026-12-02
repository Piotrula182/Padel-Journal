"""Hook Claude Code (PostToolUse): formatuje plik zaraz po edycji.

.py -> ruff (apps/api), .ts/.tsx/.js/.json/.css -> biome. Błędy formatowania nie blokują pracy.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = ROOT / "apps" / "api"

data = json.load(sys.stdin)
path = Path(data.get("tool_input", {}).get("file_path", ""))

if path.suffix == ".py" and API in path.resolve().parents:
    subprocess.run(["uv", "run", "ruff", "format", str(path)], cwd=API, check=False)
    subprocess.run(["uv", "run", "ruff", "check", "--fix", "--quiet", str(path)], cwd=API, check=False)
elif path.suffix in {".ts", ".tsx", ".js", ".mjs", ".json", ".css"}:
    subprocess.run(
        ["pnpm", "exec", "biome", "check", "--write", "--no-errors-on-unmatched", str(path)],
        cwd=ROOT,
        check=False,
    )
