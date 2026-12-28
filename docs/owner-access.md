# OWNER 추가 인증(Cloudflare Access)

최고관리자(OWNER)가 기존 로그인을 마친 뒤, 이메일 일회용 인증번호를 한 번 더 확인합니다. 인증은 1시간 동안 유지됩니다.

- 대상: `/admin/owner`, `/admin/saju` 화면이 쓰는 OWNER 전용 API 전체, OWNER 본인의 비밀번호 변경
- 대상 아님: 일반 회원, ADMIN, Google 로그인, 게스트, 팀원용 `/admin`, 사주 등 공개 서비스
- DNS 변경과 Cloudflare 프록시는 필요 없습니다. 백엔드가 요청마다 확인하므로 어떤 도메인으로 호출해도 같은 검사를 받습니다.
- 기본값은 **꺼짐**입니다. `OWNER_ACCESS_ENABLED=true`로 바꾸기 전까지 기존과 똑같이 동작합니다.

> Google OTP 방식으로 바꾸는 방법은 [owner-totp.md](owner-totp.md)에 있습니다. `OWNER_ACCESS_METHOD`가 비어 있거나 `cloudflare`일 때 이 문서의 방식이 쓰입니다.

## 백엔드 환경 변수

| 이름 | 값 |
| --- | --- |
| `OWNER_ACCESS_ENABLED` | `true`면 켜짐. 비우거나 `false`면 꺼짐. 그 밖의 값은 안전을 위해 켜짐으로 봅니다. |
| `OWNER_ACCESS_EMAIL` | 추가 인증을 허용할 이메일 1개. Cloudflare 정책의 이메일과 같아야 합니다. |
| `CF_ACCESS_TEAM_DOMAIN` | `팀이름.cloudflareaccess.com`(`https://` 없이) |
| `CF_ACCESS_CLIENT_ID` | OIDC 앱의 Client ID |
| `CF_ACCESS_CLIENT_SECRET` | OIDC 앱의 Client Secret(Sensitive로 등록) |

Vercel에서는 환경 변수를 바꾼 뒤 **백엔드를 재배포해야** 적용됩니다.

## Cloudflare 설정

메뉴 이름은 바뀔 수 있습니다. 기준 문서: [Generic OIDC](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/saas-apps/generic-oidc-saas/), [One-time PIN](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/one-time-pin/), [Session management](https://developers.cloudflare.com/cloudflare-one/access-controls/access-settings/session-management/)

1. Zero Trust 팀을 만듭니다(Free 플랜).
2. Integrations > Identity providers에서 **One-time PIN**을 추가합니다.
3. Access controls > Access settings에서 **global session duration**을 **15 minutes**로 정합니다. 이 시간 안에 다시 인증하면 인증번호를 묻지 않을 수 있어 가장 짧게 둡니다.
4. Access controls > Applications > Create new application > **SaaS application**에서 이름을 직접 입력하고 **OIDC**를 고릅니다.
   - Redirect URLs: `https://www.heymugang.com/auth/owner-callback`
   - Scopes: `openid`, `email`
   - PKCE: 켜기
   - 로그인 수단: **One-time PIN**만 선택
5. 정책을 하나만 연결합니다. Action은 **Allow**, Include는 **Emails**에 본인 이메일 1개.
   - `Login Methods = One-time PIN`을 Include에 넣지 마세요. 이메일이 있는 누구나 통과하게 됩니다.
6. Client ID와 Client Secret을 환경 변수에 넣습니다. Secret은 만들 때 한 번만 보일 수 있습니다. 채팅, Git, 화면 캡처에 남기지 마세요.

## 켜는 순서

1. 꺼진 상태로 배포하고 기존 기능을 확인합니다.
2. `OWNER_ACCESS_ENABLED`를 뺀 네 값을 먼저 등록합니다.
3. OWNER로 로그인한 창을 하나 열어 두고 `OWNER_ACCESS_ENABLED=true`로 바꾼 뒤 재배포합니다.
4. 안 되면 바로 아래 복구 절차를 따릅니다.

## 복구 절차(최고관리자 화면에 들어갈 수 없을 때)

이 기능은 OWNER 로그인과 팀원용 `/admin`을 막지 않습니다. 막히는 것은 OWNER 전용 기능과 OWNER 비밀번호 변경뿐이며, 끄면 바로 기존 방식으로 돌아갑니다. DB 변경은 필요 없습니다.

1. Vercel에 로그인해 백엔드 프로젝트 > Settings > Environment Variables를 엽니다.
2. `OWNER_ACCESS_ENABLED`를 `false`로 바꿉니다. 다른 값은 지우지 않아도 됩니다.
3. Deployments에서 현재 운영 배포를 **Redeploy**합니다.
4. OWNER로 로그인해 `/admin/owner`가 추가 인증 없이 열리는지 확인합니다.
5. 원인을 고친 뒤 다시 `true`로 바꾸고 재배포합니다.

끄고 있는 동안은 비밀번호만으로 최고관리자 기능이 열립니다. 비밀번호 유출이 의심되면 끄기 전에 Supabase 대시보드에서 OWNER 비밀번호부터 바꾸세요.

| 증상 | 확인할 곳 |
| --- | --- |
| 인증번호 메일이 오지 않음 | Cloudflare 정책의 이메일, 스팸함. 허용되지 않은 이메일에는 메일이 가지 않습니다. |
| "설정이 올바르지 않습니다"(503) | 백엔드 로그의 `owner access is misconfigured:` 뒤에 나오는 환경 변수 이름 |
| "추가 인증에 실패했습니다" | 백엔드 로그의 `owner access rejected: reason=…` |
| 메일함을 쓸 수 없음 | 위 절차로 끈 뒤 Cloudflare 정책과 `OWNER_ACCESS_EMAIL`을 새 이메일로 함께 변경 |
| Vercel에 로그인할 수 없음 | Vercel 계정 복구가 먼저입니다. Vercel, Cloudflare, Supabase의 2단계 인증 복구 코드를 따로 보관하세요. |

| 로그의 `reason` | 뜻 |
| --- | --- |
| `code_exchange_failed` | Client ID·Secret 또는 Redirect URL이 맞지 않음 |
| `email_not_allowed` | `OWNER_ACCESS_EMAIL`과 인증한 이메일이 다름 |
| `token_signature`, `token_…` | Cloudflare 토큰 검증 실패 |
| `cookie_missing`, `cookie_invalid`, `expired`, `state_mismatch` | 10분이 지났거나, 다른 브라우저·다른 로그인에서 돌아옴 |
| `service_error` | Cloudflare 연결 실패 또는 설정 오류 |

## 세션 끊기

- 지금 로그인의 추가 인증만 끝내기: 헤이무강에서 로그아웃
- 이미 발급된 추가 인증을 모두 무효로 만들기: `OWNER_ACCESS_EMAIL`이나 Cloudflare 앱(Client ID)을 바꾸고 재배포. Cloudflare에서 사용자를 차단해도 이미 발급된 인증은 최대 1시간 남습니다.
