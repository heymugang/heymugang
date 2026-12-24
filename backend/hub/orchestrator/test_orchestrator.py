import re
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))

from hub.orchestrator.app.use_cases.orchestrator_interactor import (  # noqa: E402
    LOUNGE_AGENTS,
    OrchestratorInteractor,
)
from hub.orchestrator.app.ports.input.orchestrator_use_case import OrchestratorUseCase  # noqa: E402
from spokes.member.test_member import (  # noqa: E402, F401  (supabase 는 pytest fixture)
    EMAILS,
    guest,
    login,
    new_client,
    supabase,
)

# Manager 오케스트레이터 검증: 키워드 배분, 키워드 없음(Manager), 빈 입력, OWNER 전용 접근.
# 가짜 Supabase fixture 만 쓰며 실제 .env·운영 DB 에 접근하지 않습니다.

TASKS = "/orchestrator/tasks"
FRONTEND_AGENTS = BACKEND.parent / "frontend" / "lib" / "office-agents.ts"


def assign(task: str):
    return OrchestratorInteractor().assign(task)


class TestAssignment:
    def test_interactor_implements_use_case(self):
        assert isinstance(OrchestratorInteractor(), OrchestratorUseCase)

    @pytest.mark.parametrize(
        ("task", "agent_id"),
        [
            ("로그인 API 응답 속도 개선", "backend"),
            ("FastAPI 서버에 새 엔드포인트 추가", "backend"),
            ("모바일에서 버튼이 깨지는 반응형 화면 수정", "frontend"),
            ("회귀 테스트에서 나온 버그 확인", "qa"),
            ("CCTV 통계를 차트로 시각화", "data_analyst"),
            ("새 로고와 아이콘 색상 디자인", "designer"),
            ("다음 스프린트 일정과 우선순위 정리", "manager"),
        ],
    )
    def test_assigns_by_keyword(self, task, agent_id):
        result = assign(task)
        assert result.agent_id == agent_id
        assert result.matched_keywords
        for keyword in result.matched_keywords:
            assert keyword in result.reason

    def test_picks_agent_with_most_keywords(self):
        # QA(테스트) 1개 vs Frontend(화면·버튼·반응형) 3개
        assert assign("화면 버튼 반응형 테스트").agent_id == "frontend"

    def test_english_keyword_needs_whole_word(self):
        # 'build' 안의 'ui', 'Quality' 안의 'qa' 로 잘못 배분하지 않습니다.
        result = assign("build script cleanup for quality")
        assert result.agent_id == "manager" and result.matched_keywords == []

    def test_database_is_not_data_analysis(self):
        assert assign("데이터베이스 인덱스 추가").agent_id == "backend"

    def test_case_insensitive(self):
        assert assign("REACT 컴포넌트 정리").agent_id == "frontend"

    def test_no_keyword_goes_to_manager(self):
        result = assign("점심 메뉴 추천해 줘")
        assert result.agent_id == "manager" and result.agent_name == "Manager"
        assert result.matched_keywords == []
        assert "총괄 매니저" in result.reason

    def test_agents_exist_in_frontend_lounge(self):
        # 라운지에 실제로 있는 에이전트만 고릅니다: id·name 이 프론트엔드 목록과 같아야 합니다.
        source = FRONTEND_AGENTS.read_text(encoding="utf-8")
        frontend = dict(re.findall(r'id: "([a-z_]+)",\s*name: "([^"]+)"', source))
        for agent in LOUNGE_AGENTS:
            assert frontend.get(agent.id) == agent.name


class TestApi:
    def test_owner_gets_assignment(self, supabase):
        result = login(EMAILS["owner"]).post(TASKS, json={"task": "pytest 회귀 테스트 실패 확인"})
        assert result.status_code == 200, result.text
        body = result.json()
        assert set(body) == {"agent_id", "agent_name", "reason", "matched_keywords"}
        assert body["agent_id"] == "qa" and body["agent_name"] == "QA"

    def test_owner_no_keyword_gets_manager(self, supabase):
        body = login(EMAILS["owner"]).post(TASKS, json={"task": "오늘 할 일 정리"}).json()
        assert body["agent_id"] == "manager" and body["matched_keywords"] == []

    @pytest.mark.parametrize("payload", [{"task": ""}, {"task": "   "}, {}, {"task": "x" * 1001}])
    def test_empty_or_invalid_input(self, supabase, payload):
        assert login(EMAILS["owner"]).post(TASKS, json=payload).status_code == 422

    def test_rejects_unknown_fields(self, supabase):
        result = login(EMAILS["owner"]).post(TASKS, json={"task": "버그 확인", "agent_id": "backend"})
        assert result.status_code == 422

    @pytest.mark.parametrize(("who", "status"), [("admin", 403), ("user", 403), ("guest", 401), ("anonymous", 401)])
    def test_only_owner(self, supabase, who, status):
        client = {"guest": guest, "anonymous": new_client}.get(who, lambda: login(EMAILS[who]))()
        assert client.post(TASKS, json={"task": "버그 확인"}).status_code == status

    def test_rejects_unknown_origin(self, supabase):
        client = login(EMAILS["owner"])
        result = client.post(TASKS, json={"task": "버그 확인"}, headers={"Origin": "https://evil.example"})
        assert result.status_code == 403
