"""The example plugin under examples/plugin works with the registry."""

import sys
from pathlib import Path

from modular_data_ci.registry import ModuleRegistry
from modular_data_ci.results import CheckStatus
from tests.module_fixtures import make_context, run_module

sys.path.insert(0, str(Path(__file__).parent.parent / "examples" / "plugin" / "src"))

from mdci_no_future import NoFutureTimestampsModule


def test_plugin_registers_and_runs():
    registry = ModuleRegistry()
    registry.register(NoFutureTimestampsModule)
    assert registry.names() == ["no_future_timestamps"]

    ctx = make_context(
        "CREATE TABLE e (ts TIMESTAMP)",
        "INSERT INTO e VALUES ('2026-03-10 11:00'), ('2026-03-10 12:03'), ('2026-03-11 00:00')",
    )
    outcome = run_module(NoFutureTimestampsModule, ctx, table="e", timestamp_column="ts")
    assert outcome.status is CheckStatus.FAILURE
    assert outcome.details == {"future_rows": 1}
