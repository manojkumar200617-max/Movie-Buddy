"""Phase 1: Load and clean all sheets from Movie Buddy Excel workbook."""

from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any

import openpyxl

INT_COLUMNS = ("release_year", "runtime_min", "seasons", "episodes", "vote_count")
FLOAT_COLUMNS = ("binge_hours", "rating", "popularity")
BOOL_COLUMNS = ("free_to_watch", "has_plot")
CSV_TAG_COLUMNS = (
    "genres",
    "keywords",
    "mood",
    "themes",
    "watch_with",
    "content_notes",
    "streaming_in",
    "origin_country",
)


def clean_str(value: Any) -> str | None:
    """Strip whitespace from string values and normalize blanks to None."""
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def clean_bool(value: Any) -> bool:
    """Convert Excel booleans or 0/1 flags to Python bool."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(int(value))
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes"}:
            return True
        if normalized in {"0", "false", "no", ""}:
            return False
    raise ValueError(f"Cannot parse boolean value: {value!r}")


def clean_int(value: Any) -> int | None:
    """Convert numeric Excel values (including float-encoded ints) to nullable int."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return int(round(float(value))) if isinstance(value, str) else int(value)


def clean_float(value: Any) -> float | None:
    """Convert numeric Excel values to nullable float."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return float(value)


def clean_certification(value: Any) -> str:
    """Normalize India certification; treat empty/null values as 'Unknown'."""
    cleaned = clean_str(value)
    return cleaned if cleaned is not None else "Unknown"


def split_csv_tags(value: str | None) -> list[str]:
    """Split a comma-separated tag string into trimmed unique items preserving order."""
    if not value:
        return []
    seen: set[str] = set()
    items: list[str] = []
    for part in value.split(","):
        tag = part.strip()
        if tag and tag not in seen:
            seen.add(tag)
            items.append(tag)
    return items


def read_sheet_rows(workbook: openpyxl.Workbook, sheet_name: str) -> list[dict[str, Any]]:
    """Read an Excel worksheet into a list of dicts keyed by stripped header names."""
    if sheet_name not in workbook.sheetnames:
        raise ValueError(f"Expected sheet {sheet_name!r} not found in workbook")

    ws = workbook[sheet_name]
    rows_iter = ws.iter_rows(values_only=True)
    header_row = next(rows_iter, None)
    if header_row is None:
        return []

    headers = [clean_str(col) or f"col_{idx}" for idx, col in enumerate(header_row)]
    records: list[dict[str, Any]] = []
    for row in rows_iter:
        if all(cell is None or (isinstance(cell, str) and not cell.strip()) for cell in row):
            continue
        record = {
            headers[idx]: (row[idx] if idx < len(row) else None)
            for idx in range(len(headers))
        }
        records.append(record)
    return records


def clean_titles_rows(raw_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Clean and type-normalize all rows from the Titles sheet."""
    cleaned_rows: list[dict[str, Any]] = []
    for raw in raw_rows:
        row: dict[str, Any] = {}
        for key, value in raw.items():
            if key == "certification_in":
                row[key] = clean_certification(value)
            elif key in BOOL_COLUMNS:
                row[key] = clean_bool(value)
            elif key in INT_COLUMNS:
                row[key] = clean_int(value)
            elif key in FLOAT_COLUMNS:
                row[key] = clean_float(value)
            else:
                row[key] = clean_str(value)
        cleaned_rows.append(row)
    return cleaned_rows


def clean_where_to_watch_rows(raw_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Clean and normalize all rows from the Where to watch sheet."""
    cleaned_rows: list[dict[str, Any]] = []
    for raw in raw_rows:
        row = {key: clean_str(value) for key, value in raw.items()}
        if not row.get("platform_group"):
            raise ValueError(f"Missing platform_group in Where to watch row: {row}")
        cleaned_rows.append(row)
    return cleaned_rows


def clean_generic_text_rows(raw_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Strip whitespace on all text cells for reference sheets."""
    return [{key: clean_str(value) for key, value in raw.items()} for raw in raw_rows]


def build_joined_titles_store(
    titles: list[dict[str, Any]],
    where_to_watch: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Join Where to watch entries onto Titles by title_id and parse tag lists."""
    watch_by_title: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in where_to_watch:
        title_id = entry["title_id"]
        watch_by_title[title_id].append(
            {
                "platform": entry["platform"],
                "platform_group": entry["platform_group"],
                "access_type": entry["access_type"],
                "region": entry["region"],
                "as_of": entry["as_of"],
            }
        )

    joined: list[dict[str, Any]] = []
    for title in titles:
        record = dict(title)
        for col in CSV_TAG_COLUMNS:
            record[f"{col}_list"] = split_csv_tags(record.get(col))

        watch_entries = watch_by_title.get(record["title_id"], [])
        record["where_to_watch"] = watch_entries
        record["platform_groups"] = sorted(
            {w["platform_group"] for w in watch_entries if w.get("platform_group")}
        )
        record["access_types"] = sorted(
            {w["access_type"] for w in watch_entries if w.get("access_type")}
        )
        joined.append(record)
    return joined


def _write_json(path: Path, payload: Any) -> None:
    """Write JSON with UTF-8 encoding and clean indentation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def load_and_clean_workbook(xlsx_path: Path, output_dir: Path) -> dict[str, Any]:
    """Load all 4 sheets from xlsx_path, clean them, and save outputs to output_dir."""
    if not xlsx_path.exists():
        raise FileNotFoundError(f"Source workbook not found: {xlsx_path}")

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        raw_titles = read_sheet_rows(wb, "Titles")
        raw_watch = read_sheet_rows(wb, "Where to watch")
        raw_dict = read_sheet_rows(wb, "Data dictionary")
        raw_credits = read_sheet_rows(wb, "Sources and credits")
    finally:
        wb.close()

    titles = clean_titles_rows(raw_titles)
    where_to_watch = clean_where_to_watch_rows(raw_watch)
    data_dictionary = clean_generic_text_rows(raw_dict)
    sources_and_credits = clean_generic_text_rows(raw_credits)
    titles_store = build_joined_titles_store(titles, where_to_watch)

    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "titles.json", titles)
    _write_json(output_dir / "where_to_watch.json", where_to_watch)
    _write_json(output_dir / "data_dictionary.json", data_dictionary)
    _write_json(output_dir / "sources_and_credits.json", sources_and_credits)
    _write_json(output_dir / "titles_store.json", titles_store)

    cert_counts = dict(Counter(row["certification_in"] for row in titles))
    type_counts = dict(Counter(row["type"] for row in titles))
    platform_group_counts = dict(Counter(row["platform_group"] for row in where_to_watch))
    access_type_counts = dict(Counter(row["access_type"] for row in where_to_watch))

    summary = {
        "source_workbook": str(xlsx_path),
        "output_dir": str(output_dir),
        "sheet_row_counts": {
            "Titles": len(titles),
            "Where to watch": len(where_to_watch),
            "Data dictionary": len(data_dictionary),
            "Sources and credits": len(sources_and_credits),
        },
        "titles_store_count": len(titles_store),
        "type_counts": type_counts,
        "certification_in_counts": cert_counts,
        "unique_platform_groups": len(platform_group_counts),
        "access_type_counts": access_type_counts,
    }
    _write_json(output_dir / "cleaning_summary.json", summary)
    return summary
