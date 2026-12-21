// /admin/saju API 계약: backend/persona/model/saju_model.py 의 Pydantic 모델과 필드명이 같아야 합니다.
// 개인 정보(이름·생년월일·태어난 시간·성별)와 사주 결과는 저장·반환하지 않습니다.
export type SajuRequestStatus = "processing" | "completed" | "failed";

export type SajuRequestItem = {
  id: string;
  requested_at: string;
  status: SajuRequestStatus;
  completed_at: string | null;
};

export type SajuRequestSummary = {
  total_count: number;
  processing_count: number;
  completed_count: number;
  failed_count: number;
};

export type SajuRequestList = {
  items: SajuRequestItem[];
  summary: SajuRequestSummary;
};

export type SajuRequestStatusUpdate = {
  status: SajuRequestStatus;
};
