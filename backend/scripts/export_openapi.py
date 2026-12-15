# scripts/export_openapi.py
import json
import sys
from pathlib import Path


def main() -> None:
    # Ensure project root is on sys.path so `import app.*` works when running as a script.
    project_root = Path(__file__).resolve().parents[1]  # backend/
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    # Importing the FastAPI app should not trigger startup events.
    from app.main import app  # noqa

    spec = app.openapi()

    # Write a stable JSON artifact for diff-friendly commits.
    out_path = project_root / "openapi.json"
    out_path.write_text(
        json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"[ok] wrote {out_path}")


if __name__ == "__main__":
    main()