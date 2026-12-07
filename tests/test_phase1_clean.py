"""Phase 1 data loading and cleaning tests (covers TC-DATA-01 to TC-DATA-07)."""

import json
from pathlib import Path

from src.config import BASE_DIR
from src.ingest.clean_data import (
    clean_bool,
    clean_certification,
    clean_int,
    split_csv_tags,
)

PROCESSED_DIR = BASE_DIR / "data" / "processed"


def test_clean_helper_edge_cases() -> None:
    """Verify helper normalization rules from the Data dictionary."""
    # TC-DATA-01 & TC-DATA-02
    assert clean_certification(None) == "Unknown"
    assert clean_certification("") == "Unknown"
    assert clean_certification("   ") == "Unknown"
    assert clean_certification("UA ") == "UA"
    assert clean_certification("U/A 13+") == "U/A 13+"

    # TC-DATA-03
    assert clean_bool(1) is True
    assert clean_bool(0) is False
    assert clean_bool("1") is True
    assert clean_bool("0") is False
    assert clean_bool(True) is True
    assert clean_bool(False) is False

    # TC-DATA-04 & TC-DATA-05
    assert clean_int(2008.0) == 2008
    assert clean_int(None) is None
    assert clean_int("") is None

    # CSV tag splitting
    assert split_csv_tags("Friends, Alone, Friends") == ["Friends", "Alone"]
    assert split_csv_tags(None) == []


def test_processed_files_and_row_counts_exist() -> None:
    """Verify all 4 sheets and joined store are saved in data/processed with exact counts."""
    expected_files = [
        "titles.json",
        "where_to_watch.json",
        "data_dictionary.json",
        "sources_and_credits.json",
        "titles_store.json",
        "cleaning_summary.json",
    ]
    for name in expected_files:
        assert (PROCESSED_DIR / name).exists(), f"Missing processed output: {name}"

    titles = json.loads((PROCESSED_DIR / "titles.json").read_text(encoding="utf-8"))
    watch = json.loads((PROCESSED_DIR / "where_to_watch.json").read_text(encoding="utf-8"))
    data_dict = json.loads((PROCESSED_DIR / "data_dictionary.json").read_text(encoding="utf-8"))
    credits_rows = json.loads((PROCESSED_DIR / "sources_and_credits.json").read_text(encoding="utf-8"))
    store = json.loads((PROCESSED_DIR / "titles_store.json").read_text(encoding="utf-8"))

    assert len(titles) == 3000
    assert len(watch) == 8886
    assert len(data_dict) == 46
    assert len(credits_rows) == 5
    assert len(store) == 3000


def test_titles_cleaning_invariants() -> None:
    """Verify TC-DATA-01..07 invariants across all 3,000 cleaned title records."""
    store = json.loads((PROCESSED_DIR / "titles_store.json").read_text(encoding="utf-8"))

    unknown_certs = 0
    free_count = 0
    for row in store:
        cert = row["certification_in"]
        assert isinstance(cert, str) and cert != ""
        assert cert == cert.strip()
        if cert == "Unknown":
            unknown_certs += 1

        assert isinstance(row["free_to_watch"], bool)
        assert isinstance(row["has_plot"], bool) and row["has_plot"] is True
        if row["free_to_watch"]:
            free_count += 1

        assert isinstance(row["release_year"], int)
        if row["runtime_min"] is not None:
            assert isinstance(row["runtime_min"], int)
        assert row["hook"]
        assert row["overview"]
        assert row["search_text"]
        assert len(row["where_to_watch"]) >= 1
        assert len(row["platform_groups"]) >= 1

    assert unknown_certs == 1226
    assert free_count == 710


def test_where_to_watch_platform_groups() -> None:
    """Verify all 8,886 Where to watch rows have valid platform_group and region IN."""
    watch = json.loads((PROCESSED_DIR / "where_to_watch.json").read_text(encoding="utf-8"))
    platform_groups = {row["platform_group"] for row in watch}
    regions = {row["region"] for row in watch}
    as_ofs = {row["as_of"] for row in watch}

    assert len(platform_groups) == 22
    assert regions == {"IN"}
    assert as_ofs == {"2026-11-21"}
