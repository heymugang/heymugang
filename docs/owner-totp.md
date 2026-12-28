# OWNER 추가 인증(Google OTP)

최고관리자(OWNER)가 기존 로그인을 마친 뒤, Google Authenticator에 표시된 6자리 번호를 한 번 더 입력합니다. 인증은 1시간 동안 유지됩니다. Supabase Auth의 [TOTP MFA](https://supabase.com/docs/guides/auth/auth-mfa/totp)를 씁니다.

- 대상과 대상이 아닌 기능은 [Cloudflare 방식](owner-access.md)과 같습니다. 일반 회원, ADMIN, Google 로그인은 바뀌지 않습니다.
- DB 마이그레이션은 필요 없습니다. OTP는 Supabase Auth에, 승인한 OTP의 ID는 OWNER 계정의 `app_metadata`에 저장됩니다.

## 백엔드 환경 변수

| 이름 | 값 |
| --- | --- |
| `OWNER_ACCESS_ENABLED` | `true`면 추가 인증을 요구합니다. |
| `OWNER_ACCESS_METHOD` | `totp`면 Google OTP, 비우거나 `cloudflare`면 기존 이메일 인증. 그 밖의 값이면 최고관리자 기능이 503으로 막힙니다. |
| `OWNER_TOTP_SETUP_CODE` | 최초 등록과 분실 복구 때만 넣는 32자 이상 무작위 코드(Sensitive로 등록). 한 번 등록에 성공하면 같은 코드는 다시 쓸 수 없습니다. |

Vercel에서는 환경 변수를 바꾼 뒤 **백엔드를 재배포해야** 적용됩니다.

설정 코드가 필요한 이유: OTP가 등록되지 않은 상태에서 비밀번호만 아는 사람이 먼저 자기 휴대폰을 등록하는 것을 막습니다. 비밀번호 관리자의 비밀번호 생성 기능으로 만들고, 채팅이나 Git에 남기지 마세요.

## 전환 순서

1. `OWNER_ACCESS_METHOD`를 넣지 않고 배포합니다. Cloudflare 인증이 그대로 유지됩니다.
2. `OWNER_TOTP_SETUP_CODE`를 등록하고 재배포합니다.
3. OWNER로 로그인해 `/admin/owner-otp`에서 설정 코드를 넣고, QR 코드를 스캔한 뒤 6자리 번호를 입력합니다.
   - 등록하면 다른 기기의 OWNER 로그인이 해제되고, Cloudflare 인증도 한 번 다시 해야 합니다.
   - 휴대폰 분실에 대비해 같은 QR 코드를 두 번째 기기에도 스캔하거나, 설정 키를 비밀번호 관리자에 보관하세요. 등록을 마치면 QR 코드와 키는 다시 볼 수 없습니다.
4. `OWNER_ACCESS_METHOD=totp`로 바꾸고 `OWNER_TOTP_SETUP_CODE`를 지운 뒤 재배포합니다.
5. 새로 로그인해 6자리 번호로 `/admin/owner`가 열리는지 확인합니다.
6. 문제가 있으면 `OWNER_ACCESS_METHOD=cloudflare`로 되돌리고 재배포합니다. 검증이 끝날 때까지 Cloudflare 설정과 `CF_ACCESS_*`, `OWNER_ACCESS_EMAIL`을 지우지 마세요.

## 휴대폰을 바꿀 때(기존 OTP를 쓸 수 있음)

`/admin/owner-otp`에서 지금 쓰는 번호를 입력하고 새 휴대폰으로 QR 코드를 스캔합니다. 새 번호를 확인할 때까지 기존 OTP가 유지됩니다. 도중에 다른 곳에서 기존 OTP로 인증하면 등록이 취소되므로 처음부터 다시 하세요.

## 휴대폰을 잃어버렸을 때

1. Vercel 백엔드 프로젝트에 **새** `OWNER_TOTP_SETUP_CODE`를 등록하고 재배포합니다.
2. OWNER로 로그인해 `/admin/owner-otp`에서 **휴대폰을 잃어버려 OTP를 쓸 수 없어요**를 누르고 설정 코드를 넣습니다. 이때 기존 OTP는 모두 해제됩니다.
3. 새 휴대폰으로 QR 코드를 스캔하고 번호를 입력합니다. 다른 기기의 로그인도 모두 해제됩니다.
4. `OWNER_TOTP_SETUP_CODE`를 지우고 재배포합니다.

휴대폰과 비밀번호가 함께 유출된 것 같으면 먼저 Supabase 대시보드에서 OWNER 비밀번호를 바꾸세요.

이 절차는 Vercel 계정을 신뢰의 기준으로 삼습니다. Vercel과 Supabase 계정에 2단계 인증을 켜고 복구 코드를 따로 보관하세요. Vercel에 로그인할 수 없으면 Vercel 계정 복구가 먼저입니다.

## 문제 확인

| 증상 | 확인할 곳 |
| --- | --- |
| 번호가 계속 틀림 | 휴대폰의 날짜·시간을 자동으로 설정. 앞뒤 30초까지만 허용됩니다. |
| "인증 시도가 너무 많습니다" | 15분에 5회까지. 내가 틀리지 않았다면 비밀번호가 유출된 것이니 바로 바꾸세요. |
| "설정 코드가 준비되지 않았습니다" | `OWNER_TOTP_SETUP_CODE`가 없거나 32자보다 짧음, 또는 재배포하지 않음 |
| "등록된 Google OTP가 없습니다"인데 등록한 적이 있음 | 등록을 끝까지 마치지 않았거나, 이 화면을 거치지 않은 다른 MFA가 Supabase에 추가됨. 분실 절차로 다시 등록 |
| 503 | 로그의 `owner access is misconfigured:` 뒤에 나오는 환경 변수 이름 |
| 502 | 로그의 `owner totp … rejected: status=… code=…` |

## 알아둘 점

- OTP로 인증하면 OTP를 거치지 않은 다른 기기의 OWNER 로그인은 해제됩니다(Supabase 동작).
- Supabase는 이미 쓴 번호를 다시 거부하지 않아, 같은 번호가 최대 90초 정도 유효합니다. 번호를 다른 사람에게 보여 주지 마세요.
