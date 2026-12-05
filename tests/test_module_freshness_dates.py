"""Freshness on DATE columns and timezone-aware timestamps."""

from modular_data_ci.modules.freshness import FreshnessModule
from modular_data_ci.results import CheckStatus
from tests.module_fixtures import make_context, run_module


def test_date_column_counts_from_midnight():
    ctx = make_context("CREATE TABLE d (day DATE)", "INSERT INTO d VALUES ('2026-03-09')")
    # run time is 2026-03-10 12:00 UTC: the newest row is 36h old
    ok = run_module(FreshnessModule, ctx, table="d", timestamp_column="day", max_age="2d")
    late = run_module(FreshnessModule, ctx, table="d", timestamp_column="day", max_age="1d")
    assert ok.status is CheckStatus.SUCCESS
    assert late.status is CheckStatus.FAILURE
    assert late.details["age_seconds"] == 36 * 3600


def test_timestamptz_column():
    ctx = make_context(
        "SET TimeZone = 'America/Sao_Paulo'",
        "CREATE TABLE e (ts TIMESTAMPTZ)",
        "INSERT INTO e VALUES ('2026-03-10 08:00:00-03:00')",
    )
    outcome = run_module(FreshnessModule, ctx, table="e", timestamp_column="ts", max_age="2h")
    assert outcome.status is CheckStatus.SUCCESS
    assert outcome.details["age_seconds"] == 3600
