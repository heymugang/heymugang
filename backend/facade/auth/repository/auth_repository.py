import hashlib
import logging
import os
import time

import httpx
from fastapi import HTTPException

from ...config.facade_config import refresh_env

logger = logging.getLogger("uvicorn.error")
TIMEOUT_SECONDS = 5
CACHE_SECONDS = 300
FAILED_CACHE_SECONDS = 60
MAX_CACHE_SIZE = 1000


class AuthRepository:
    """Data access: Supabase Auth API 호출(로그인·회원가입·로그아웃·사용자 조회)과 접근 토큰의 사용자 ID 조회.

    활동 기록 때마다 Supabase 를 호출하지 않도록 결과를 서버 메모리에 잠시 보관합니다.
    캐시 키는 토큰 원문이 아니라 SHA-256 해시이며, 토큰·원시 오류 응답은 로그에 남기지 않습니다.
    """

    _cache: dict[str, tuple[float, str | None]] = {}

    def __init__(self):
        pass

    async def auth_api(
        self, method: str, path: str, *, token=None, body=None, client: httpx.AsyncClient | None = None
    ) -> httpx.Response:
        """Supabase Auth API 를 호출합니다(backend/main.py 의 auth_request 를 그대로 옮김).

        client: 여러 요청을 한 연결로 보내야 할 때만 넘깁니다(닫는 것은 넘긴 쪽이 합니다).
        """
        if client is None:
            async with httpx.AsyncClient(timeout=10) as new_client:
                return await self.auth_api(method, path, token=token, body=body, client=new_client)
        refresh_env()
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
        if not url or not key:
            raise HTTPException(503, "백엔드의 Supabase 환경 변수를 확인하세요.")

        headers = {"apikey": key}
        if token:
            headers["Authorization"] = f"Bearer {token}"

        try:
            result = await client.request(
                method, f"{url.rstrip('/')}/auth/v1/{path}",
                headers=headers, json=body,
            )
        except httpx.RequestError as error:
            logger.warning("auth request failed: %s", type(error).__name__)
            raise HTTPException(502, "인증 서버에 연결할 수 없습니다.") from None
        if result.status_code == 429:
            raise HTTPException(429, "잠시 후 다시 시도해 주세요.")
        if result.status_code >= 500:
            raise HTTPException(502, "인증 서버 오류입니다.")
        return result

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
