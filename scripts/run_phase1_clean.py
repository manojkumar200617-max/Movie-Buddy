"""CLI entrypoint for Phase 1: load and clean all sheets into data/processed."""

from __future__ import annotations

import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import load_settings
from src.ingest.clean_data import load_and_clean_workbook


def main() -> None:
    """Run Phase 1 cleaning and print row counts and sample rows."""
    settings = load_settings()
    output_dir = settings.base_dir / "data" / "processed"
    summary = load_and_clean_workbook(settings.data_xlsx_path, output_dir)

    print("=== Phase 1 Cleaning Summary ===")
    print(json.dumps(summary["sheet_row_counts"], indent=2))
    print(f"Joined titles_store count: {summary['titles_store_count']}")
    print(f"Certifications: {summary['certification_in_counts']}")
    print(f"Unique platform_groups: {summary['unique_platform_groups']}")

    for filename, fields in [
        ("titles.json", ["title_id", "type", "title", "language", "release_year", "runtime_min", "certification_in", "free_to_watch", "streaming_in"]),
        ("where_to_watch.json", ["title_id", "title", "platform", "platform_group", "access_type", "region", "as_of"]),
        ("data_dictionary.json", ["sheet", "column", "meaning", "source", "used_for"]),
        ("sources_and_credits.json", ["item", "credit"]),
    ]:
        rows = json.loads((output_dir / filename).read_text(encoding="utf-8"))
        print(f"\n=== Sample rows from {filename} (total={len(rows)}) ===")
        for sample in rows[:3]:
            compact = {k: sample.get(k) for k in fields}
            print(json.dumps(compact, ensure_ascii=False))


if __name__ == "__main__":
    main()
