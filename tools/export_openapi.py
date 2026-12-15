"""Export the local FastAPI contract or check the committed copy."""

import argparse
import json
from pathlib import Path

from ai_service.main import app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the saved contract differs.")
    args = parser.parse_args()
    target = Path(__file__).resolve().parents[1] / "docs/api-contract.json"
    schema = app.openapi()
    if args.check:
        if not target.exists() or json.loads(target.read_text(encoding="utf-8")) != schema:
            parser.exit(1, "OpenAPI differs. Run python -m tools.export_openapi.\n")
    else:
        target.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(schema['paths'])} paths, {len(schema['components']['schemas'])} schemas")


if __name__ == "__main__":
    main()
