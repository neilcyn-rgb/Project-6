"""Dead-letter queue writer.

Failures at any pipeline stage land here as JSON files under
`data/dlq/<source>/<yyyy-mm-dd>/<uuid>.json` so they can be replayed
later via `phase-zero dlq-replay` once the underlying issue is fixed.
"""
from __future__ import annotations

import json
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import structlog

from phase_zero.core.config import data_dir

log = structlog.get_logger(__name__)


def write(
    *,
    source: str,
    stage: str,
    error: BaseException,
    payload: Any,
) -> Path:
    """Write a DLQ entry. `payload` should be JSON-serializable."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_dir = data_dir() / "dlq" / source / today
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{uuid4()}.json"
    record = {
        "source": source,
        "stage": stage,
        "error_type": type(error).__name__,
        "error_message": str(error),
        "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__)),
        "payload": _to_jsonable(payload),
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
    log.warning("dlq.write", source=source, stage=stage, path=str(path), error=str(error))
    return path


def _to_jsonable(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, bytes):
        try:
            return obj.decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            return repr(obj)
    if hasattr(obj, "__dict__"):
        return {k: _to_jsonable(v) for k, v in vars(obj).items()}
    return obj
