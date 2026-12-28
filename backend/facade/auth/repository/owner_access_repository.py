import logging
import os
import re
from dataclasses import dataclass
from typing import get_args

import httpx
from fastapi import HTTPException

from ...config.facade_config import refresh_env
from ..model.auth_model import OwnerAccessMethod

ENABLED_ENV = "OWNER_ACCESS_ENABLED"
METHOD_ENV = "OWNER_ACCESS_METHOD"
EMAIL_ENV = "OWNER_ACCESS_EMAIL"
TEAM_DOMAIN_ENV = "CF_ACCESS_TEAM_DOMAIN"
CLIENT_ID_ENV = "CF_ACCESS_CLIENT_ID"
CLIENT_SECRET_ENV = "CF_ACCESS_CLIENT_SECRET"
# Client Secret 을 다른 서버로 보내지 않도록 Cloudflare Access 팀 주소만 허용합니다.
TEAM_DOMAIN_PATTERN = re.compile(r"[a-z0-9-]+\.cloudflareaccess\.com")
CLIENT_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")
TIMEOUT_SECONDS = 10

logger = logging.getLogger("uvicorn.error")


@dataclass(frozen=True)
class OwnerAccessSettings:
    email: str
    client_id: str
    client_secret: str
    # OIDC issuer. 인증·토큰·공개키 주소가 모두 이 주소 아래에 있습니다.
    issuer: str


class OwnerAccessRepository:
    """Data access: Cloudflare Access(OIDC) 설정·토큰 교환·공개키. 코드·토큰·비밀값·이메일은 로그에 남기지 않습니다."""

    def __init__(self):
        pass

    @staticmethod
    def enabled() -> bool:
        """비어 있거나 false 일 때만 꺼집니다. 오타 같은 다른 값은 보호가 풀리지 않도록 켜진 것으로 봅니다."""
        refresh_env()
        return os.getenv(ENABLED_ENV, "").strip().lower() not in ("", "false")

    @staticmethod
    def method() -> OwnerAccessMethod:
        """추가 인증 방식. 비어 있으면 기존 Cloudflare 입니다. 모르는 값이면 보호를 풀지 않고 거부합니다."""
        refresh_env()
        value = os.getenv(METHOD_ENV, "").strip().lower() or "cloudflare"
        if value not in get_args(OwnerAccessMethod):
            logger.error("owner access is misconfigured: %s", METHOD_ENV)
            raise HTTPException(503, "최고관리자 추가 인증 설정이 올바르지 않습니다. 복구 절차를 확인해 주세요.")
        return value

    @staticmethod
    def settings() -> OwnerAccessSettings:
        refresh_env()
        email = os.getenv(EMAIL_ENV, "").strip().lower()
        team_domain = os.getenv(TEAM_DOMAIN_ENV, "").strip().lower()
        client_id = os.getenv(CLIENT_ID_ENV, "").strip()
        client_secret = os.getenv(CLIENT_SECRET_ENV, "").strip()
        invalid = [
            name for name, valid in (
                (EMAIL_ENV, "@" in email),
                (TEAM_DOMAIN_ENV, TEAM_DOMAIN_PATTERN.fullmatch(team_domain)),
                (CLIENT_ID_ENV, CLIENT_ID_PATTERN.fullmatch(client_id)),
                (CLIENT_SECRET_ENV, client_secret),
            ) if not valid
        ]
        if invalid:
            logger.error("owner access is misconfigured: %s", ", ".join(invalid))
            raise HTTPException(503, "Cloudflare 추가 인증 설정이 올바르지 않습니다. 복구 절차를 확인해 주세요.")
        issuer = f"https://{team_domain}/cdn-cgi/access/sso/oidc/{client_id}"
        return OwnerAccessSettings(email, client_id, client_secret, issuer)

    @staticmethod
    async def _request(action: str, method: str, url: str, **kwargs) -> dict | None:
        """성공한 JSON 객체만 돌려줍니다. Cloudflare 가 거부했거나 형식이 다르면 None 입니다."""
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                result = await client.request(method, url, headers={"Accept": "application/json"}, **kwargs)
        except httpx.RequestError as error:
            logger.warning("owner access %s request failed: %s", action, type(error).__name__)
            raise HTTPException(502, "Cloudflare 인증 서버에 연결할 수 없습니다.") from None
        if not result.is_success:
            logger.warning("owner access %s rejected: status=%s", action, result.status_code)
            return None
        try:
            payload = result.json()
        except ValueError:
            return None
        return payload if isinstance(payload, dict) else None

    async def exchange_code(
        self, settings: OwnerAccessSettings, code: str, code_verifier: str, redirect_uri: str
    ) -> dict | None:
        return await self._request("token", "POST", f"{settings.issuer}/token", data={
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": code_verifier,
            "redirect_uri": redirect_uri,
            "client_id": settings.client_id,
            "client_secret": settings.client_secret,
        })

    async def find_key(self, settings: OwnerAccessSettings, key_id: str) -> dict | None:
        """토큰의 kid 와 같은 공개키. 주소는 토큰이 아니라 서버 설정으로만 정합니다."""
        payload = await self._request("keys", "GET", f"{settings.issuer}/jwks")
        keys = (payload or {}).get("keys")
        for key in keys if isinstance(keys, list) else []:
            if isinstance(key, dict) and key.get("kid") == key_id:
                return key
        return None
