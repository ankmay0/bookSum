"""Writes docs/api-contracts/openapi.json from the code. With --check it only says whether the file is current."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.main import app  # noqa: E402

FILE = Path(__file__).parent.parent / "docs/api-contracts/openapi.json"
contract = json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"

if "--check" not in sys.argv:
    FILE.write_text(contract, encoding="utf-8", newline="\n")
elif FILE.read_text(encoding="utf-8") != contract:
    sys.exit("The API changed. Run: uv run python scripts/save_api_contract.py")
