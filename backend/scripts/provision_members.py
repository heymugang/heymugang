"""지정 회원 일괄 등록 도구(서버 관리자가 터미널에서 직접 실행).

기본은 미리보기입니다. 대상과 권한을 확인한 뒤 --apply 를 붙여야 실제로 등록합니다.

    cd backend
    python -m scripts.provision_members /저장소/밖/members.csv
    python -m scripts.provision_members /저장소/밖/members.csv --apply --password-file /저장소/밖/passwords.csv

- CSV 머리글: email,real_name,role,team_name (role 은 admin 또는 user, team_name 은 비워도 됩니다)
- 이미 등록된 회원은 건너뛰고, 계정만 있으면 비밀번호를 바꾸지 않고 회원으로 등록하며, 없으면 새로 만듭니다.
- 임시 비밀번호는 계정마다 무작위로 만들어 --password-file 에만 적습니다. 화면·로그에는 출력하지 않습니다.
- 명단과 비밀번호 파일은 저장소 안에 둘 수 없습니다(Git 유출 방지).
"""

import argparse
import asyncio
import csv
import secrets
from pathlib import Path

from fastapi import HTTPException

from facade.config import facade_config  # noqa: F401  (backend/.env 로드)
from spokes.member.model.member_model import MemberCreate, MemberItem, MemberRegister
from spokes.member.service.member_service import MemberService

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ACTION_LABELS = {"create": "새 계정 생성", "register": "기존 계정 등록", "skip": "이미 등록됨(건너뜀)"}


def outside_repository(value: str) -> Path:
    path = Path(value).resolve()
    if path.is_relative_to(REPOSITORY_ROOT):
        raise argparse.ArgumentTypeError("저장소 밖의 경로를 지정해 주세요.")
    return path


def read_roster(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = [{key: (value or "").strip() for key, value in row.items() if key} for row in csv.DictReader(file)]
    seen: set[str] = set()
    for line, row in enumerate(rows, start=2):
        row["email"] = row.get("email", "").lower()
        if row["email"] in seen:
            raise SystemExit(f"{line}행: 같은 이메일이 두 번 있습니다.")
        seen.add(row["email"])
        try:
            MemberCreate(**member_fields(row), email=row["email"], password=secrets.token_urlsafe(12))
        except ValueError:
            raise SystemExit(f"{line}행: email, real_name, role(admin 또는 user)을 확인해 주세요.") from None
    return rows


def member_fields(row: dict[str, str]) -> dict[str, str | None]:
    return {
        "real_name": row.get("real_name", ""),
        "role": row.get("role", "").lower(),
        "team_name": row.get("team_name") or None,
    }


def plan_action(existing: MemberItem | None) -> str:
    if existing is None:
        return "create"
    return "skip" if existing.role else "register"


async def provision(roster: list[dict[str, str]], password_file: Path | None) -> None:
    service = MemberService()
    members = (await service.list_members()).items
    by_email = {member.email.lower(): member for member in members}
    owner = next((member for member in members if member.role == "owner"), None)

    print(f"OWNER: {'등록됨' if owner else '없음 (owner_seed SQL 을 먼저 실행해 주세요)'}")
    for row in roster:
        existing = by_email.get(row["email"])
        action = plan_action(existing)
        note = ""
        if existing and existing.role and existing.role != row["role"].lower():
            note = f" / 현재 권한 {existing.role} 은 바꾸지 않습니다"
        print(f"- {row['role'].upper():5} {row['real_name']} <{row['email']}> "
              f"{service.display_name(row['email'])}: {ACTION_LABELS[action]}{note}")
    counts = {role: sum(row["role"].lower() == role for row in roster) for role in ("admin", "user")}
    print(f"합계: ADMIN {counts['admin']}명, USER {counts['user']}명")

    if password_file is None:
        print("미리보기입니다. 아무것도 바꾸지 않았습니다.")
        return
    if owner is None:
        raise SystemExit("OWNER 가 없어 등록하지 않았습니다.")

    # 'x': 이미 있는 파일은 덮어쓰지 않습니다.
    with password_file.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["email", "temporary_password"])
        for row in roster:
            existing = by_email.get(row["email"])
            action = plan_action(existing)
            if action == "skip":
                continue
            try:
                if existing:
                    await service.register_member(owner.user_id, existing.user_id, MemberRegister(**member_fields(row)))
                else:
                    password = secrets.token_urlsafe(12)
                    # 계정을 만들기 전에 먼저 적어, 중간에 멈춰도 비밀번호를 잃지 않습니다.
                    writer.writerow([row["email"], password])
                    file.flush()
                    await service.create_member(
                        owner.user_id, MemberCreate(**member_fields(row), email=row["email"], password=password)
                    )
            except HTTPException as error:
                raise SystemExit(f"{row['email']}: {error.detail} (여기서 멈췄습니다. 다시 실행하면 이어서 등록합니다)") from None
            print(f"완료: {row['email']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="지정 회원 일괄 등록(기본: 미리보기)")
    parser.add_argument("roster", type=outside_repository)
    parser.add_argument("--apply", action="store_true", help="실제로 등록합니다")
    parser.add_argument("--password-file", type=outside_repository, help="임시 비밀번호를 적을 새 파일")
    args = parser.parse_args()
    if args.apply != bool(args.password_file):
        parser.error("--apply 와 --password-file 은 함께 지정해 주세요.")
    asyncio.run(provision(read_roster(args.roster), args.password_file))


if __name__ == "__main__":
    main()
