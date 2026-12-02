"""No future timestamps: rows must not be dated after the run's start (plus a margin)."""

from __future__ import annotations

from datetime import timedelta

from pydantic import Field

from modular_data_ci.config.types import Duration
from modular_data_ci.modules import ExecutionContext, ModuleParams, ValidationModule
from modular_data_ci.modules._sql import timestamp_param, where_clause
from modular_data_ci.results import CheckOutcome


class NoFutureParams(ModuleParams):
    table: str = Field(min_length=1)
    timestamp_column: str = Field(min_length=1)
    margin: Duration = timedelta(minutes=5)
    """Clock skew tolerated between the database and the runner."""
    where: str | None = None


class NoFutureTimestampsModule(ValidationModule[NoFutureParams]):
    name = "no_future_timestamps"
    params_model = NoFutureParams

    def run(self, params: NoFutureParams, context: ExecutionContext) -> CheckOutcome:
        source = context.source
        column = source.quote(params.timestamp_column)
        limit = timestamp_param(source, context.now + params.margin)
        condition = f"{column} > {source.placeholder('limit')}"
        table = source.quote(params.table)
        sql = f"SELECT COUNT(*) FROM {table}{where_clause(params.where, condition)}"
        count = int(source.scalar(sql, {"limit": limit}) or 0)
        if count:
            return CheckOutcome.failure(f"{count} row(s) dated in the future", future_rows=count)
        return CheckOutcome.success("no rows dated in the future")
