"""Compatibility imports for the former GitExchange-owned intake module."""

from context.poubelle_intake_processor_0308 import (
    IssueRootResolver,
    PoubelleIntakeError,
    PoubelleIntakeProcessor,
    SOURCE_ISSUE_SNAPSHOT_SCHEMA,
)
from contracts.poubelle_intake import POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS

GitExchangeServerPlanCellularIntakeError = PoubelleIntakeError
GitExchangeServerPlanProjectIntakePublisher = PoubelleIntakeProcessor
SDF_INTAKE_CELL_REQUEST_TIMEOUT_SECONDS = POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS

__all__ = (
    "GitExchangeServerPlanCellularIntakeError",
    "GitExchangeServerPlanProjectIntakePublisher",
    "IssueRootResolver",
    "PoubelleIntakeError",
    "PoubelleIntakeProcessor",
    "SDF_INTAKE_CELL_REQUEST_TIMEOUT_SECONDS",
    "SOURCE_ISSUE_SNAPSHOT_SCHEMA",
)
