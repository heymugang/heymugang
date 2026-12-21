import type { AgentStatus, OfficeAgent } from "@/lib/office-types";

// 실제 멀티 에이전트 엔진이 연동되기 전까지 쓰는 임시(Mock) 데이터입니다.
// is_mock 이 true 인 에이전트는 화면에 "임시 데이터"로 표시됩니다. CEO 만수의 우편함과 만수도령의 사주 요청 관리 페이지만 실제 API 와 연동됩니다.
export const OFFICE_AGENTS: OfficeAgent[] = [
  {
    id: "manager",
    name: "Manager",
    role: "총괄 매니저",
    summary: "전체 업무 지시 및 프로젝트 관리",
    status: "working",
    current_task: "이번 주 스프린트 우선순위 정리",
    responsibilities: ["에이전트별 업무 배분", "일정·마일스톤 관리", "작업 결과 검토 및 승인"],
    skills: ["기획", "일정 관리", "의사결정"],
    is_mock: true,
  },
  {
    id: "backend",
    name: "Backend",
    role: "백엔드 개발자",
    summary: "Python, FastAPI, API 및 서버 관리",
    status: "working",
    current_task: "우편함 API 응답 속도 점검",
    responsibilities: ["FastAPI 엔드포인트 개발", "데이터베이스 연동 및 데이터 관리", "서버 배포·모니터링"],
    skills: ["Python", "FastAPI", "PostgreSQL"],
    is_mock: true,
  },
  {
    id: "frontend",
    name: "Frontend",
    role: "프론트엔드 개발자",
    summary: "Next.js, React, 화면 구현",
    status: "idle",
    current_task: "다음 화면 작업 대기",
    responsibilities: ["Next.js 페이지 구현", "반응형·접근성 개선", "API 연동 화면 개발"],
    skills: ["Next.js", "React", "Tailwind CSS"],
    is_mock: true,
  },
  {
    id: "data_analyst",
    name: "Data Analyst",
    role: "데이터 분석가",
    summary: "데이터 분석, 머신러닝, 시각화",
    status: "working",
    current_task: "CCTV 배분 결과 리포트 작성",
    responsibilities: ["공공데이터 전처리·분석", "머신러닝 모델 학습·평가", "차트·지도 시각화"],
    skills: ["pandas", "scikit-learn", "시각화"],
    is_mock: true,
  },
  {
    id: "designer",
    name: "Designer",
    role: "디자이너",
    summary: "UI/UX, 이미지 및 디자인 관리",
    status: "done",
    current_task: "오피스 픽셀 캐릭터 시안 완료",
    responsibilities: ["UI/UX 설계", "픽셀 아트·이미지 제작", "브랜드 디자인 가이드 관리"],
    skills: ["UI/UX", "픽셀 아트", "브랜딩"],
    is_mock: true,
  },
  {
    id: "qa",
    name: "QA",
    role: "QA 엔지니어",
    summary: "오류 탐색, 코드 검증, 테스트",
    status: "error",
    current_task: "회귀 테스트 중 실패 1건 확인 필요",
    responsibilities: ["기능·회귀 테스트", "버그 리포트 작성", "코드 품질 검증"],
    skills: ["pytest", "ESLint", "테스트 설계"],
    is_mock: true,
  },
  {
    id: "saju",
    name: "만수도령",
    role: "사주풀이 전문가",
    summary: "사주팔자 해석 및 운세 풀이",
    status: "idle",
    current_task: "만수도령의 사주방 새 요청 대기 중",
    responsibilities: ["만수도령의 사주방 요청 현황 확인", "요청별 처리 상태 관리", "생년월일시 기반 사주팔자 풀이"],
    skills: ["사주명리", "오행 분석", "운세 해설"],
    is_mock: true,
  },
];

export const CEO_MANSU: Omit<OfficeAgent, "status" | "current_task"> = {
  id: "ceo_mansu",
  name: "CEO Mansu",
  role: "CEO 만수",
  summary: "이메일 문의 및 우편함 관리",
  responsibilities: ["홈페이지 문의 메일 확인", "첨부파일 확인", "Gmail 로 회신"],
  skills: ["우편함 관리", "ceo.mansu@heymugang.com"],
  is_mock: false,
};

export const STATUS_LABELS: Record<AgentStatus, string> = {
  working: "작업 중",
  idle: "대기 중",
  error: "오류",
  done: "완료",
};

// 상태 색: 작업 중=초록, 대기 중=보라, 오류=빨강, 완료=파랑
export const STATUS_STYLES: Record<AgentStatus, { dot: string; badge: string }> = {
  working: {
    dot: "bg-emerald-500",
    badge: "border-emerald-600/40 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  },
  idle: {
    dot: "bg-violet-500",
    badge: "border-violet-600/40 bg-violet-500/15 text-violet-700 dark:text-violet-300",
  },
  error: {
    dot: "bg-red-500",
    badge: "border-red-600/40 bg-red-500/15 text-red-700 dark:text-red-300",
  },
  done: {
    dot: "bg-sky-500",
    badge: "border-sky-600/40 bg-sky-500/15 text-sky-700 dark:text-sky-300",
  },
};
