// 백엔드 backend/facade/auth/model/auth_model.py 의 OwnerAccess* 스키마와 필드명이 같아야 합니다.

/** 추가 인증 뒤 돌아갈 화면: /admin/owner, /admin/saju, /account */
export type OwnerAccessReturn = "owner" | "saju" | "account";

/** GET /auth/owner-access */
export type OwnerAccessStatus = {
  /** false: 추가 인증 기능이 꺼진 상태 */
  required: boolean;
  /** 남은 인증 시간(초). 0 이면 다시 인증해야 합니다. */
  expires_in: number;
};

/** POST /auth/owner-access/start */
export type OwnerAccessStart = { return_to: OwnerAccessReturn };
export type OwnerAccessStartResult = { authorization_url: string };

/** POST /auth/owner-access/callback */
export type OwnerAccessCallback = { code: string; state: string };
export type OwnerAccessResult = { return_path: string };
