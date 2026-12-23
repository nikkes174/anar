from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from miniapp.models import BackgroundJob


async def enqueue_job(
    session: AsyncSession,
    *,
    job_type: str,
    payload: dict[str, Any],
    run_at: datetime,
    idempotency_key: str,
    max_attempts: int = 8,
) -> uuid.UUID | None:
    statement = (
        insert(BackgroundJob)
        .values(
            id=uuid.uuid4(),
            job_type=job_type,
            payload=payload,
            run_at=run_at,
            status="pending",
            max_attempts=max_attempts,
            idempotency_key=idempotency_key,
        )
        .on_conflict_do_nothing(index_elements=[BackgroundJob.idempotency_key])
        .returning(BackgroundJob.id)
    )
    result = await session.execute(statement)
    return result.scalar_one_or_none()
