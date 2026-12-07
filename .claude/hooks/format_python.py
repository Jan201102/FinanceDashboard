"""Claude Code PostToolUse hook: format the edited Python file with black."""

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    payload = json.load(sys.stdin.buffer)
    path = Path(payload.get("tool_input", {}).get("file_path", "")).resolve()
    if path.suffix not in {".py", ".pyi"} or not path.is_relative_to(PROJECT_ROOT):
        return 0

    result = subprocess.run(
        [sys.executable, "-m", "black", "--quiet", str(path)],
        cwd=PROJECT_ROOT,
        stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        sys.stderr.buffer.write(result.stderr)
        return 2  # Exit code 2 shows stderr to Claude, e.g. for syntax errors.
    return 0


if __name__ == "__main__":
    sys.exit(main())
