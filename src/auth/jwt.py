from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt

from config import get_settings

JWT - payload

Opaque - random string

# REVIEW 12: в токене только sub, роль читается из БД на каждый запрос — для монолита это плюс
# (отзыв мгновенный). При разделении всем сервисам нужен доступ к users. А HS256 — общий секрет:
# кто проверяет токен, тот может и выпустить админский.
# JWT или opaque? Сейчас гибрид: JWT, но с походом в БД, как у opaque. Opaque (случайная строка,
# данные у auth) — отзыв и logout из коробки, но каждый запрос идёт в auth или кеш. JWT с ролью
# и RS256/EdDSA проверяется локально, но живёт до exp: нужны короткий TTL и refresh.
def create_access_token(subject: UUID) -> str:
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {"sub": str(subject), "exp": expire, role: "", userdata: ""}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
