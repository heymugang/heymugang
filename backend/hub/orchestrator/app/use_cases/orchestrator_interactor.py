import re
from dataclasses import dataclass

from ..ports.input.orchestrator_use_case import OrchestratorUseCase, TaskAssignment


@dataclass(frozen=True)
class LoungeAgent:
    id: str
    name: str
    role: str
    keywords: tuple[str, ...]


# 라운지(OWNER 오피스 가운데 책상)에 실제로 앉아 있는 에이전트. VACANT 자리는 넣지 않습니다.
# id·name·role 은 frontend/lib/office-agents.ts 와 같아야 합니다. 키워드는 소문자로 적습니다.
# '데이터'만 단독으로 두지 않습니다('데이터베이스'가 Data Analyst 로 잘못 가지 않도록).
MANAGER = LoungeAgent(
    "manager", "Manager", "총괄 매니저",
    ("일정", "우선순위", "스프린트", "마일스톤", "업무 배분", "기획", "승인", "schedule", "plan"),
)
LOUNGE_AGENTS: tuple[LoungeAgent, ...] = (
    MANAGER,
    LoungeAgent(
        "backend", "Backend", "백엔드 개발자",
        ("백엔드", "서버", "엔드포인트", "데이터베이스", "배포", "파이썬",
         "api", "fastapi", "python", "db", "postgresql", "backend"),
    ),
    LoungeAgent(
        "frontend", "Frontend", "프론트엔드 개발자",
        ("프론트", "화면", "페이지", "버튼", "반응형", "접근성", "리액트",
         "next.js", "nextjs", "react", "tailwind", "frontend"),
    ),
    LoungeAgent(
        "data_analyst", "Data Analyst", "데이터 분석가",
        ("데이터 분석", "분석", "통계", "머신러닝", "시각화", "차트", "리포트", "전처리",
         "pandas", "scikit-learn", "ml"),
    ),
    LoungeAgent(
        "designer", "Designer", "디자이너",
        ("디자인", "픽셀", "이미지", "브랜드", "로고", "아이콘", "색상",
         "ui", "ux", "figma", "design"),
    ),
    LoungeAgent(
        "qa", "QA", "QA 엔지니어",
        ("테스트", "버그", "오류", "에러", "검증", "회귀", "품질",
         "qa", "pytest", "eslint", "test", "bug"),
    ),
)


def _matches(keyword: str, text: str) -> bool:
    # 영문 키워드는 단어 단위로 찾습니다('ui'가 'build' 안에서 잡히지 않도록). 한글은 조사가 붙으므로 포함 여부로 찾습니다.
    if keyword.isascii():
        return re.search(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])", text) is not None
    return keyword in text


# 오케스트레이터 유스케이스 구현: Manager 에이전트가 작업 내용의 키워드로 담당 에이전트를 고릅니다.
# 다른 에이전트를 실제로 실행하지 않고, 누구에게 맡길지만 정합니다.
class OrchestratorInteractor(OrchestratorUseCase):

    def __init__(self):
        pass

    def assign(self, task: str) -> TaskAssignment:
        text = task.lower()
        best: LoungeAgent | None = None
        best_keywords: list[str] = []
        # 맞는 키워드가 가장 많은 에이전트를 고릅니다. 개수가 같으면 LOUNGE_AGENTS 순서가 앞선 쪽입니다.
        for agent in LOUNGE_AGENTS:
            found = [keyword for keyword in agent.keywords if _matches(keyword, text)]
            if len(found) > len(best_keywords):
                best, best_keywords = agent, found

        if best is None:
            return TaskAssignment(
                agent_id=MANAGER.id,
                agent_name=MANAGER.name,
                reason="맞는 담당 키워드가 없어 총괄 매니저가 직접 검토한 뒤 배분합니다.",
                matched_keywords=[],
            )
        return TaskAssignment(
            agent_id=best.id,
            agent_name=best.name,
            reason=f"작업 내용의 '{', '.join(best_keywords)}' 키워드가 {best.role} 담당 업무와 맞습니다.",
            matched_keywords=best_keywords,
        )
