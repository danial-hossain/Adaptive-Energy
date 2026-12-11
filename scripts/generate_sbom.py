from __future__ import annotations

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "sbom" / "software_bill_of_materials.json"


def main() -> int:
    result = subprocess.run(
        ["python", "-m", "pip", "list", "--format=json"],
        check=True,
        capture_output=True,
        text=True,
    )
    packages = json.loads(result.stdout)
    document = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "type": "application",
        "name": "Adaptive-Energy",
        "components": [
            {"type": "library", "name": package["name"], "version": package["version"]}
            for package in packages
        ],
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
