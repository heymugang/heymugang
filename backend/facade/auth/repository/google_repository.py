import logging
import os

import httpx
from fastapi import HTTPException

from ...config.facade_config import refresh_env

CLIENT_ID_ENV = "GOOGLE_OAUTH_CLIENT_ID"
CLIENT_SECRET_ENV = "GOOGLE_OAUTH_CLIENT_SECRET"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TIMEOUT_SECONDS = 10

logger = logging.getLogger("uvicorn.error")


class GoogleRepository:
    """Data access: Google OAuth 토큰 교환. 코드·토큰·클라이언트 비밀값은 로그에 남기지 않습니다."""

    def __init__(self):
        pass

    @staticmethod
    def client() -> tuple[str, str]:
        refresh_env()
        client_id = os.getenv(CLIENT_ID_ENV, "").strip()
        client_secret = os.getenv(CLIENT_SECRET_ENV, "").strip()
        if not client_id or not client_secret:
            raise HTTPException(503, "Google 로그인이 아직 준비되지 않았습니다. 이메일로 로그인해 주세요.")
        return client_id, client_secret

    async def exchange_code(self, code: str, code_verifier: str, redirect_uri: str) -> dict | None:
        """인증 코드를 Google 에서 직접 토큰으로 바꿉니다. Google 이 거부하면 None 입니다."""
        client_id, client_secret = self.client()
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.post(
                    TOKEN_URL,
                    data={
                        "grant_type": "authorization_code",
                        "code": code,
                        "code_verifier": code_verifier,
                        "redirect_uri": redirect_uri,
                        "client_id": client_id,
                        "client_secret": client_secret,
                    },
                )
        except httpx.RequestError as error:
            logger.warning("google token request failed: %s", type(error).__name__)
            raise HTTPException(502, "Google 인증 서버에 연결할 수 없습니다.") from None
        if result.status_code >= 500:
            raise HTTPException(502, "Google 인증 서버 오류입니다. 잠시 후 다시 시도해 주세요.")
        if not result.is_success:
            logger.warning("google token exchange rejected: status=%s", result.status_code)
            return None
        try:
            payload = result.json()
        except ValueError:
            return None
        return payload if isinstance(payload, dict) else None
