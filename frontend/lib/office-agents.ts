import type { AgentStatus, OfficeAgent } from "@/lib/office-types";

// 실제 멀티 에이전트 엔진이 연동되기 전까지 쓰는 임시(Mock) 데이터입니다.
// is_mock 이 true 인 에이전트는 화면에 "임시 데이터"로 표시됩니다. CEO 만수의 우편함과 만수도령의 사주 요청 관리 페이지만 실제 API 와 연동됩니다.
export const OFFICE_AGENTS: OfficeAgent[] = [
  {
    id: "architect",
    name: "Architect",
    role: "시스템 아키텍트",
    summary: "전체 시스템 구조 설계 및 기술 의사결정",
    status: "working",
    current_task: "서비스 계층 구조 점검",
    responsibilities: ["시스템 구조 설계", "기술 표준·아키텍처 규칙 관리", "주요 변경의 설계 검토"],
    skills: ["시스템 설계", "API 설계", "기술 검토"],
    is_mock: true,
  },
  {
    id: "gamer",
    name: "Gamer",
    role: "게임 기획·테스터",
    summary: "게임형 콘텐츠 기획 및 플레이 테스트",
    status: "idle",
    current_task: "새 콘텐츠 플레이 테스트 대기",
    responsibilities: ["게임형 콘텐츠 아이디어 제안", "플레이 테스트 및 사용성 의견 정리", "재미 요소·난이도 점검"],
    skills: ["게임 기획", "플레이 테스트", "사용자 경험"],
    is_mock: true,
  },
  {
    id: "dba",
    name: "DBA",
    role: "데이터베이스 관리자",
    summary: "데이터베이스 설계, 성능 및 백업 관리",
    status: "working",
    current_task: "조회가 느린 쿼리 점검",
    responsibilities: ["테이블·인덱스 설계", "쿼리 성능 점검", "백업·접근 권한 관리"],
    skills: ["PostgreSQL", "Supabase", "SQL"],
    is_mock: true,
  },
  {
    id: "developer",
    name: "Developer",
    role: "풀스택 개발자",
    summary: "화면과 API 기능 개발",
    status: "working",
    current_task: "다음 기능 화면과 API 연동",
    responsibilities: ["Next.js 화면 구현", "FastAPI 엔드포인트 개발", "기능 테스트 및 오류 수정"],
    skills: ["Next.js", "FastAPI", "TypeScript"],
    is_mock: true,
  },
  {
    id: "operator",
    name: "Operator",
    role: "서비스 운영자",
    summary: "서비스 운영 및 사용자 문의 대응",
    status: "idle",
    current_task: "새 운영 요청 대기",
    responsibilities: ["서비스 운영 현황 확인", "사용자 문의 분류·전달", "공지 및 운영 일정 관리"],
    skills: ["서비스 운영", "고객 응대", "이슈 관리"],
    is_mock: true,
  },
  {
    id: "publisher",
    name: "Publisher",
    role: "웹 퍼블리셔",
    summary: "화면 마크업, 반응형 및 접근성 관리",
    status: "done",
    current_task: "오피스 화면 배치 개편 완료",
    responsibilities: ["화면 마크업·스타일 구현", "반응형 화면 점검", "웹 접근성 개선"],
    skills: ["HTML", "Tailwind CSS", "웹 접근성"],
    is_mock: true,
  },
  {
    id: "devops",
    name: "DevOps",
    role: "데브옵스 엔지니어",
    summary: "배포 자동화, 서버 및 모니터링 관리",
    status: "error",
    current_task: "배포 점검 중 경고 1건 확인 필요",
    responsibilities: ["배포 파이프라인 관리", "서버 상태 모니터링", "장애 대응 및 복구"],
    skills: ["CI/CD", "Vercel", "모니터링"],
    is_mock: true,
  },
  {
    id: "zero_trust",
    name: "Zero Trust",
    role: "제로 트러스트 보안 담당",
    summary: "접근 권한 검증, 보안 정책 관리, 비정상 접근 감시",
    status: "working",
    current_task: "접근 권한 검증 기준 점검",
    responsibilities: ["접근 권한 검증", "보안 정책 관리", "비정상 접근 감시"],
    skills: ["Zero Trust", "접근 제어", "보안 모니터링"],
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
