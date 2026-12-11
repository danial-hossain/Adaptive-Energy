from __future__ import annotations

from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.yml"


def main() -> int:
    text = COMPOSE.read_text(encoding="utf-8")
    bad = []
    for line in text.splitlines():
        match = re.search(r"\bimage:\s*([^\s#]+)", line)
        if not match:
            continue
        image = match.group(1)
        if image.endswith(":latest") or "@sha256:" not in image and ":" not in image:
            bad.append(image)
    if bad:
        print("Unpinned Docker images: " + ", ".join(bad))
        return 1
    print("Docker image tags are pinned.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
