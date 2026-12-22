import hashlib
import json
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from models.idempotency import IdempotencyRecord
from utils.exceptions import ConflictError


def hash_request_body(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class IdempotencyService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def lock_key(self, user_id: UUID, key: str) -> None:
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
            {"lock_key": f"{user_id}:{key}"},
        )

    async def get(self, user_id: UUID, key: str) -> IdempotencyRecord | None:
        return await self.session.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.user_id == user_id,
                IdempotencyRecord.key == key,
            )
        )

    async def replay_or_conflict(
        self,
        record: IdempotencyRecord,
        *,
        method: str,
        path: str,
        body_hash: str,
    ) -> tuple[int, dict[str, Any]]:
        if record.body_hash != body_hash or record.method != method or record.path != path:
            raise ConflictError("Idempotency key was reused with a different request")
        return record.response_code, record.response_body

    async def store(
        self,
        *,
        user_id: UUID,
        key: str,
        method: str,
        path: str,
        body_hash: str,
        response_code: int,
        response_body: dict[str, Any],
    ) -> None:
        self.session.add(
            IdempotencyRecord(
                user_id=user_id,
                key=key,
                method=method,
                path=path,
                body_hash=body_hash,
                response_code=response_code,
                response_body=response_body,
            )
        )
