import argparse
import csv
from datetime import datetime
from pathlib import Path
import re

EMAIL_REGEX = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
DATE_FORMAT_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CLEAN_COLUMNS = ["full_name", "email", "domain", "company", "updated_at"]
REJECTED_COLUMNS = ["id", "reason"]


def normalize_name(name: str) -> str:
    """Trim whitespace and convert a name to Title Case."""
    return " ".join(name.split()).title()


def normalize_email(email: str) -> str:
    """Trim whitespace and lowercase an email address."""
    return email.strip().lower()


def is_valid_email(email: str) -> bool:
    """Return True if the normalized email matches EMAIL_REGEX."""
    return bool(EMAIL_REGEX.fullmatch(email))


def parse_date(date_str: str) -> datetime | None:
    """Parse a strict YYYY-MM-DD date string, returning None if invalid."""
    cleaned = date_str.strip()
    if not DATE_FORMAT_REGEX.fullmatch(cleaned):
        return None
    try:
        return datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError:
        return None


def extract_domain(email: str) -> str:
    """Return the domain portion after '@' from a valid email."""
    return email.split("@", 1)[1]


def merge_records(
    existing: dict[str, str], incoming: dict[str, str]
) -> dict[str, str]:
    """Merge two normalized records with the same email.

    The record with the more recent updated_at wins field-by-field; any empty
    field in the newer record falls back to the older record's value.
    """
    existing_dt = datetime.strptime(existing["updated_at"], "%Y-%m-%d")
    incoming_dt = datetime.strptime(incoming["updated_at"], "%Y-%m-%d")

    if incoming_dt >= existing_dt:
        newer, older = incoming, existing
    else:
        newer, older = existing, incoming

    return {
        "full_name": newer["full_name"] or older["full_name"],
        "email": newer["email"],
        "domain": newer["domain"],
        "company": newer["company"] or older["company"],
        "updated_at": newer["updated_at"],
    }


def resolve_input_path(input_arg: str) -> Path:
    """Resolve input CSV path directly or relative to this script's directory."""
    candidate = Path(input_arg)
    if candidate.exists():
        return candidate
    script_relative = Path(__file__).resolve().parent / input_arg
    if script_relative.exists():
        return script_relative
    return candidate


def run_pipeline(
    input_path: Path | str,
    clean_path: Path | str | None = None,
    rejected_path: Path | str | None = None,
) -> tuple[int, int]:
    """Read raw contacts CSV, normalize/validate/deduplicate, and write outputs.

    Returns (clean_count, rejected_count).
    """
    in_path = Path(input_path)
    out_dir = in_path.parent
    clean_out = Path(clean_path) if clean_path is not None else out_dir / "clean.csv"
    rejected_out = (
        Path(rejected_path) if rejected_path is not None else out_dir / "rejected.csv"
    )

    deduped: dict[str, dict[str, str]] = {}
    rejected_rows: list[dict[str, str]] = []

    with in_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        try:
            raw_headers = next(reader)
        except StopIteration:
            raw_headers = []

        headers = [h.strip() for h in raw_headers]

        for row in reader:
            if not row or all(not cell.strip() for cell in row):
                continue

            row_id = row[0].strip() if row else ""
            try:
                if len(row) != len(headers):
                    raise ValueError("malformed_row")

                record = {
                    headers[i]: row[i].strip() for i in range(len(headers))
                }
                row_id = record.get("id", row_id)

                email = normalize_email(record.get("email", ""))
                if not email:
                    rejected_rows.append({"id": row_id, "reason": "missing_email"})
                    continue

                if not is_valid_email(email):
                    rejected_rows.append({"id": row_id, "reason": "invalid_email"})
                    continue

                updated_at = record.get("updated_at", "")
                if parse_date(updated_at) is None:
                    rejected_rows.append({"id": row_id, "reason": "invalid_date"})
                    continue

                normalized = {
                    "full_name": normalize_name(record.get("full_name", "")),
                    "email": email,
                    "domain": extract_domain(email),
                    "company": record.get("company", ""),
                    "updated_at": updated_at,
                }

                if email in deduped:
                    deduped[email] = merge_records(deduped[email], normalized)
                else:
                    deduped[email] = normalized
            except Exception as exc:
                reason = str(exc) if str(exc) == "malformed_row" else "malformed_row"
                rejected_rows.append({"id": row_id, "reason": reason})

    clean_out.parent.mkdir(parents=True, exist_ok=True)
    with clean_out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CLEAN_COLUMNS)
        writer.writeheader()
        writer.writerows(deduped.values())

    rejected_out.parent.mkdir(parents=True, exist_ok=True)
    with rejected_out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REJECTED_COLUMNS)
        writer.writeheader()
        writer.writerows(rejected_rows)

    return len(deduped), len(rejected_rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Clean and deduplicate contacts CSV.")
    parser.add_argument(
        "input_csv",
        nargs="?",
        default="contacts.csv",
        help="Path to the input contacts CSV file (default: contacts.csv)",
    )
    args = parser.parse_args(argv)

    input_path = resolve_input_path(args.input_csv)
    clean_count, rejected_count = run_pipeline(input_path)
    print(
        f"Pipeline completed successfully: {clean_count} clean contacts, "
        f"{rejected_count} rejected rows."
    )


if __name__ == "__main__":
    main()

