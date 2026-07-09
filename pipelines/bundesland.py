"""Re-export of backend.core.bundesland for the ingestion pipeline modules.

The identifiers moved to backend/core so the app layer (bot keyboards,
question scopes) doesn't depend on the pipelines package; this shim keeps
the pipeline modules' existing imports working.
"""

from backend.core.bundesland import (
    BUNDESLAENDER,
    CODE_TO_BUL_ID,
    NAME_TO_CODE,
    STATE_CODES,
    scope_sort_key,
)

__all__ = [
    "BUNDESLAENDER",
    "CODE_TO_BUL_ID",
    "NAME_TO_CODE",
    "STATE_CODES",
    "scope_sort_key",
]
