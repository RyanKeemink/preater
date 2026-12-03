import pytest
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import StandardProfile, StandardProfileInterval


def test_standard_profile_is_seeded_and_normalized():
    with SessionLocal() as db:
        profile = db.scalar(select(StandardProfile))
        assert profile is not None
        assert profile.profile_code == "E4A_21"
        assert profile.profile_version == "1.00"
        assert profile.application_year == 2025
        assert profile.data_calendar_year == 2026
        assert profile.afname_sum == pytest.approx(1.99996572, abs=1e-7)
        assert profile.invoeding_sum == pytest.approx(2.00000013, abs=1e-7)
        assert db.scalar(
            select(func.count()).select_from(StandardProfileInterval).where(
                StandardProfileInterval.profile_id == profile.id
            )
        ) == 35040

        factors = db.scalars(
            select(StandardProfileInterval.afname_factor)
            .where(StandardProfileInterval.profile_id == profile.id)
            .order_by(StandardProfileInterval.interval_index)
        ).all()
        assert sum(factors) == pytest.approx(1.0, abs=1e-9)

        repeated_clock_intervals = db.scalars(
            select(StandardProfileInterval)
            .where(StandardProfileInterval.cest_start.like("25-10-2026 02:%"))
            .order_by(StandardProfileInterval.interval_index)
        ).all()
        assert len(repeated_clock_intervals) == 8
        assert len({interval.cest_start for interval in repeated_clock_intervals}) == 4
        assert [
            interval.interval_index for interval in repeated_clock_intervals
        ] == sorted(interval.interval_index for interval in repeated_clock_intervals)


def test_profile_seed_is_idempotent(client):
    with SessionLocal() as db:
        count_before = db.query(StandardProfileInterval).count()
        profile_count_before = db.query(StandardProfile).count()
        assert count_before == 35040
        assert profile_count_before == 1
