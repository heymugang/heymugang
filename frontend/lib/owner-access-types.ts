// 백엔드 backend/facade/auth/model/auth_model.py 의 OwnerAccess*, OwnerTotp* 스키마와 필드명이 같아야 합니다.

/** 추가 인증 뒤 돌아갈 화면: /admin/owner, /admin/saju, /account */
export type OwnerAccessReturn = "owner" | "saju" | "account";

/** 추가 인증 방식: Cloudflare 이메일 인증번호 / Google OTP */
export type OwnerAccessMethod = "cloudflare" | "totp";

/** GET /auth/owner-access, POST /auth/owner-totp/verify */
export type OwnerAccessStatus = {
  /** false: 추가 인증 기능이 꺼진 상태 */
  required: boolean;
  /** 남은 인증 시간(초). 0 이면 다시 인증해야 합니다. */
  expires_in: number;
  method: OwnerAccessMethod;
  /** true: 등록을 마친 Google OTP 가 있음 */
  totp_registered: boolean;
};

/** POST /auth/owner-access/start */
export type OwnerAccessStart = { return_to: OwnerAccessReturn };
export type OwnerAccessStartResult = { authorization_url: string };

/** POST /auth/owner-access/callback */
export type OwnerAccessCallback = { code: string; state: string };
export type OwnerAccessResult = { return_path: string };

/** POST /auth/owner-totp/verify, POST /auth/owner-totp/confirm */
export type OwnerTotpCode = { code: string };
export type OwnerTotpResult = { totp_registered: true };

/** POST /auth/owner-totp/setup: 지금 쓰는 OTP 번호와 서버 설정 코드 중 하나만 보냅니다. */
export type OwnerTotpSetup = { code: string } | { setup_code: string };
export type OwnerTotpSetupResult = {
  /** QR 코드 이미지(data URI). 저장하지 않고 등록 화면에만 표시합니다. */
  qr_code: string;
  secret: string;
};
