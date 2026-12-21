import hashlib
import logging
import os
import time

import httpx

logger = logging.getLogger("uvicorn.error")
TIMEOUT_SECONDS = 5
CACHE_SECONDS = 300
FAILED_CACHE_SECONDS = 60
MAX_CACHE_SIZE = 1000


class AuthRepository:
    """Data access: Supabase Auth 에서 접근 토큰의 사용자 ID 를 조회합니다.

    활동 기록 때마다 Supabase 를 호출하지 않도록 결과를 서버 메모리에 잠시 보관합니다.
    캐시 키는 토큰 원문이 아니라 SHA-256 해시이며, 토큰·원시 오류 응답은 로그에 남기지 않습니다.
    """

    _cache: dict[str, tuple[float, str | None]] = {}

    def __init__(self):
        pass

    async def find_user_id(self, access_token: str) -> str | None:
        cache_key = hashlib.sha256(access_token.encode()).hexdigest()
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

        url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
        if not url or not key:
            return None
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.get(
                    f"{url}/auth/v1/user",
                    headers={"apikey": key, "Authorization": f"Bearer {access_token}"},
                )
        except httpx.RequestError as error:
            logger.warning("auth user lookup failed: %s", type(error).__name__)
            return None

        user_id: str | None = None
        if result.is_success:
            user_id = str((result.json() or {}).get("id") or "") or None
        elif result.status_code >= 500:
            return None

        if len(self._cache) >= MAX_CACHE_SIZE:
            self._cache.clear()
        ttl = CACHE_SECONDS if user_id else FAILED_CACHE_SECONDS
        self._cache[cache_key] = (now + ttl, user_id)
        return user_id
