import csv
import hashlib
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as OrmSession

from app.constants import (
    EXPECTED_PROFILE_CALENDAR_YEAR_COUNT,
    PROFILE_AFNAME_COLUMN,
    PROFILE_APPLICATION_YEAR_COLUMN,
    PROFILE_APPLICATION_YEAR_ROW,
    PROFILE_CATEGORY_COLUMN,
    PROFILE_CATEGORY_ROW,
    PROFILE_CEST_END_COLUMN,
    PROFILE_CEST_START_COLUMN,
    PROFILE_CET_TIMESTAMP_COLUMN,
    PROFILE_CSV_DELIMITER,
    PROFILE_DIRECTION_ROW,
    PROFILE_FIRST_DIRECTION_COLUMN,
    PROFILE_IDENTITY_COLUMN,
    PROFILE_INVOEDING_COLUMN,
    PROFILE_METADATA_ROW_COUNT,
    PROFILE_REQUIRED_INTERVAL_COLUMN_COUNT,
    PROFILE_SECOND_DIRECTION_COLUMN,
    PROFILE_TIMESTAMP_FORMAT,
    PROFILE_TYPE_COLUMN,
    PROFILE_TYPE_ROW,
    PROFILE_VERSION_ROW,
    QUARTER_HOUR_INTERVALS_PER_YEAR,
    STANDARD_PROFILE_INSERT_BATCH_SIZE,
)
from app.models import StandardProfile, StandardProfileInterval

PROFILE_PATH = Path(__file__).resolve().parents[1] / "data" / "standard-profile-2026.csv"
SOURCE_URL = (
    "https://energiedatawijzer.nl/app/uploads/Documenten/Profielen/Profielen/"
    "Profielen-elektriciteit-2026-v1.01.zip"
)
SOURCE_FILENAME = "Standaardprofielen elektriciteit 2026 versie 1.00.csv"
LEGACY_PROFILE_CODE = "E4A_21"
LEGACY_PROFILE_VERSION = "1.00"


def _read_source() -> tuple[dict[str, object], list[dict[str, object]]]:
    """Parse, validate, and normalize the bundled Energiedatawijzer profile.

    Returns:
        Profile metadata and ordered interval rows with normalized A and I factors.

    Raises:
        ValueError: If metadata, interval values, or yearly row counts are invalid.
    """
    content = PROFILE_PATH.read_bytes()
    rows = list(
        csv.reader(
            content.decode("utf-8-sig").splitlines(),
            delimiter=PROFILE_CSV_DELIMITER,
        )
    )
    if len(rows) < PROFILE_METADATA_ROW_COUNT:
        raise ValueError(f"Standard-profile source is incomplete: {PROFILE_PATH}")

    version_match = re.fullmatch(
        r"([A-Z0-9_]+)\s+([0-9.]+)",
        rows[PROFILE_VERSION_ROW][PROFILE_IDENTITY_COLUMN],
    )
    if version_match is None:
        raise ValueError("Standard-profile code and version could not be read")

    application_year = int(
        rows[PROFILE_APPLICATION_YEAR_ROW][PROFILE_APPLICATION_YEAR_COLUMN]
    )
    category_code = rows[PROFILE_CATEGORY_ROW][PROFILE_CATEGORY_COLUMN]
    profile_type = rows[PROFILE_TYPE_ROW][PROFILE_TYPE_COLUMN]
    direction_codes = (
        rows[PROFILE_DIRECTION_ROW][PROFILE_FIRST_DIRECTION_COLUMN],
        rows[PROFILE_DIRECTION_ROW][PROFILE_SECOND_DIRECTION_COLUMN],
    )
    parsed: list[dict[str, object]] = []
    afname_total = Decimal(0)
    invoeding_total = Decimal(0)
    calendar_years: set[int] = set()

    for row in rows[PROFILE_METADATA_ROW_COUNT:]:
        if len(row) < PROFILE_REQUIRED_INTERVAL_COLUMN_COUNT:
            raise ValueError("A standard-profile interval row has fewer than five columns")
        try:
            cet = row[PROFILE_CET_TIMESTAMP_COLUMN]
            datetime.strptime(cet, PROFILE_TIMESTAMP_FORMAT)
            interval_start = datetime.strptime(
                row[PROFILE_CEST_START_COLUMN], PROFILE_TIMESTAMP_FORMAT
            )
            datetime.strptime(row[PROFILE_CEST_END_COLUMN], PROFILE_TIMESTAMP_FORMAT)
            year = interval_start.year
            calendar_years.add(year)
            afname = Decimal(row[PROFILE_AFNAME_COLUMN])
            invoeding = Decimal(row[PROFILE_INVOEDING_COLUMN])
        except (ValueError, ArithmeticError) as exc:
            raise ValueError("A standard-profile interval contains invalid values") from exc
        afname_total += afname
        invoeding_total += invoeding
        parsed.append(
            {
                "cet_timestamp": cet,
                "cest_start": row[PROFILE_CEST_START_COLUMN],
                "cest_end": row[PROFILE_CEST_END_COLUMN],
                "afname": afname,
                "invoeding": invoeding,
            }
        )

    if (
        len(parsed) != QUARTER_HOUR_INTERVALS_PER_YEAR
        or len(calendar_years) != EXPECTED_PROFILE_CALENDAR_YEAR_COUNT
    ):
        raise ValueError(
            "Standard-profile source must contain "
            f"{QUARTER_HOUR_INTERVALS_PER_YEAR:,} intervals from one year"
        )
    if afname_total <= 0 or invoeding_total <= 0:
        raise ValueError("Standard-profile directions must have positive totals")

    metadata: dict[str, object] = {
        "profile_code": version_match.group(1),
        "profile_version": version_match.group(2),
        "category_code": category_code,
        "profile_type": profile_type,
        "direction_codes": ",".join(direction_codes),
        "application_year": application_year,
        "data_calendar_year": calendar_years.pop(),
        "source_url": SOURCE_URL,
        "source_filename": SOURCE_FILENAME,
        "source_hash": hashlib.sha256(content).hexdigest(),
        "afname_sum": float(afname_total),
        "invoeding_sum": float(invoeding_total),
    }

    for index, interval in enumerate(parsed):
        interval["interval_index"] = index
        interval["afname_factor"] = float(interval.pop("afname") / afname_total)
        interval["invoeding_factor"] = float(interval.pop("invoeding") / invoeding_total)
    return metadata, parsed


def seed_standard_profile(db: OrmSession) -> None:
    """Idempotently replace or insert the standard-profile metadata and intervals.

    Args:
        db: Active transaction-bound SQLAlchemy session.
    """
    metadata, intervals = _read_source()
    profile = db.scalar(
        select(StandardProfile).where(
            StandardProfile.profile_code == metadata["profile_code"],
            StandardProfile.profile_version == metadata["profile_version"],
        )
    )
    if profile is None and metadata["profile_code"] == "E1A_AZI":
        profile = db.scalar(
            select(StandardProfile).where(
                StandardProfile.profile_code == LEGACY_PROFILE_CODE,
                StandardProfile.profile_version == LEGACY_PROFILE_VERSION,
            )
        )
    if profile is not None:
        count = db.scalar(
            select(func.count())
            .select_from(StandardProfileInterval)
            .where(StandardProfileInterval.profile_id == profile.id)
        )
        if (
            profile.source_hash == metadata["source_hash"]
            and count == QUARTER_HOUR_INTERVALS_PER_YEAR
        ):
            return
        db.execute(
            delete(StandardProfileInterval).where(
                StandardProfileInterval.profile_id == profile.id
            )
        )
        for key, value in metadata.items():
            setattr(profile, key, value)
    else:
        profile = StandardProfile(**metadata)
        db.add(profile)
        db.flush()

    db.flush()
    for start in range(0, len(intervals), STANDARD_PROFILE_INSERT_BATCH_SIZE):
        batch = intervals[start : start + STANDARD_PROFILE_INSERT_BATCH_SIZE]
        db.bulk_insert_mappings(
            StandardProfileInterval,
            [{"profile_id": profile.id, **interval} for interval in batch],
        )
