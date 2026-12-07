import csv
from pathlib import Path

from pipeline import (
    extract_domain,
    is_valid_email,
    merge_records,
    normalize_email,
    normalize_name,
    parse_date,
    run_pipeline,
)


def test_normalization_and_domain():
    assert normalize_name("  john   SMITH  ") == "John Smith"
    assert normalize_name("ali raza") == "Ali Raza"
    assert normalize_email("  John.Smith@Acme.COM ") == "john.smith@acme.com"
    assert extract_domain("john.smith@acme.com") == "acme.com"


def test_email_validation():
    assert is_valid_email("john.smith@acme.com") is True
    assert is_valid_email("ali.raza@initech.co") is True
    assert is_valid_email("sara@@globex.io") is False
    assert is_valid_email("tom.hardy@gmail") is False
    assert is_valid_email("no-at-sign.com") is False


def test_date_validation():
    assert parse_date("2026-11-01") is not None
    assert parse_date("not-a-date") is None
    assert parse_date("2026-02-30") is None
    assert parse_date("2026-1-5") is None


def test_merge_newer_wins_and_fills_empty_fields():
    older = {
        "full_name": "John Smith",
        "email": "john.smith@acme.com",
        "domain": "acme.com",
        "company": "Acme Inc",
        "updated_at": "2026-11-01",
    }
    newer = {
        "full_name": "John Smith",
        "email": "john.smith@acme.com",
        "domain": "acme.com",
        "company": "",
        "updated_at": "2026-11-20",
    }

    merged_forward = merge_records(older, newer)
    assert merged_forward["company"] == "Acme Inc"
    assert merged_forward["updated_at"] == "2026-11-20"

    # Order-independent: older arriving after newer still preserves newer date
    # and fills empty fields from older.
    newer_missing_name = {
        "full_name": "",
        "email": "maria@umbrella.org",
        "domain": "umbrella.org",
        "company": "Umbrella Corp",
        "updated_at": "2026-11-05",
    }
    older_with_name = {
        "full_name": "Maria Lopez",
        "email": "maria@umbrella.org",
        "domain": "umbrella.org",
        "company": "",
        "updated_at": "2026-10-01",
    }
    merged_reverse = merge_records(newer_missing_name, older_with_name)
    assert merged_reverse["full_name"] == "Maria Lopez"
    assert merged_reverse["company"] == "Umbrella Corp"
    assert merged_reverse["updated_at"] == "2026-11-05"


def test_pipeline_validation_reasons_and_deduplication(tmp_path: Path):
    input_csv = tmp_path / "contacts.csv"
    input_csv.write_text(
        "\n".join(
            [
                "id, full_name, email, company, updated_at",
                "1, john SMITH, John.Smith@Acme.com, Acme Inc, 2026-11-01",
                "2, Sara Khan, sara@@globex.io, Globex, 2026-10-12",
                "3, John Smith, john.smith@acme.com, , 2026-11-20",
                "4, Nina Patel, nina.patel@hooli.com, Hooli, not-a-date",
                "5, Chris Evans, , Stark Industries, 2026-11-15",
            ]
        ),
        encoding="utf-8",
    )

    clean_csv = tmp_path / "clean.csv"
    rejected_csv = tmp_path / "rejected.csv"
    clean_count, rejected_count = run_pipeline(input_csv, clean_csv, rejected_csv)

    assert clean_count == 1
    assert rejected_count == 3

    with clean_csv.open("r", encoding="utf-8", newline="") as f:
        clean_rows = list(csv.DictReader(f))
    assert clean_rows == [
        {
            "full_name": "John Smith",
            "email": "john.smith@acme.com",
            "domain": "acme.com",
            "company": "Acme Inc",
            "updated_at": "2026-11-20",
        }
    ]

    with rejected_csv.open("r", encoding="utf-8", newline="") as f:
        rejected_rows = list(csv.DictReader(f))
    assert rejected_rows == [
        {"id": "2", "reason": "invalid_email"},
        {"id": "4", "reason": "invalid_date"},
        {"id": "5", "reason": "missing_email"},
    ]


def test_malformed_row_does_not_crash_pipeline(tmp_path: Path):
    input_csv = tmp_path / "malformed.csv"
    input_csv.write_text(
        "\n".join(
            [
                "id, full_name, email, company, updated_at",
                "99, broken row without enough columns",
                "100, Jane Doe, jane@example.com, Example Co, 2026-11-10",
            ]
        ),
        encoding="utf-8",
    )

    clean_csv = tmp_path / "clean.csv"
    rejected_csv = tmp_path / "rejected.csv"
    clean_count, rejected_count = run_pipeline(input_csv, clean_csv, rejected_csv)

    assert clean_count == 1
    assert rejected_count == 1

    with rejected_csv.open("r", encoding="utf-8", newline="") as f:
        rejected_rows = list(csv.DictReader(f))
    assert rejected_rows == [{"id": "99", "reason": "malformed_row"}]

