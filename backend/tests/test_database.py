import pytest
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import StandardProfile, StandardProfileInterval
from app.seed_profiles import seed_standard_profile


def test_standard_profile_is_seeded_and_normalized():
    with SessionLocal() as db:
        profile = db.scalar(select(StandardProfile))
        assert profile is not None
        assert profile.profile_code == "E1A_AZI"
        assert profile.profile_version == "1.00"
        assert profile.category_code == "E1A"
        assert profile.profile_type == "AZI"
        assert profile.direction_codes == "A,I"
        assert profile.application_year == 2026
        assert profile.data_calendar_year == 2026
        assert profile.afname_sum == pytest.approx(0.99999916, abs=1e-8)
        assert profile.invoeding_sum == pytest.approx(0.99999736, abs=1e-8)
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
        midday_interval = db.scalar(
            select(StandardProfileInterval).where(
                StandardProfileInterval.profile_id == profile.id,
                StandardProfileInterval.cest_start == "01-06-2026 12:00",
            )
        )
        assert midday_interval is not None
        assert midday_interval.afname_factor > 0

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


def test_legacy_e4a_profile_is_replaced_by_e1a_profile():
    with SessionLocal.begin() as db:
        profile = db.scalar(select(StandardProfile))
        assert profile is not None
        profile.profile_code = "E4A_21"
        profile.source_hash = "legacy-profile-hash"

    with SessionLocal.begin() as db:
        seed_standard_profile(db)

    with SessionLocal() as db:
        profiles = db.scalars(select(StandardProfile)).all()
        assert len(profiles) == 1
        assert profiles[0].profile_code == "E1A_AZI"
        assert profiles[0].profile_type == "AZI"
        assert db.scalar(
            select(func.count()).select_from(StandardProfileInterval).where(
                StandardProfileInterval.profile_id == profiles[0].id
            )
        ) == 35040
