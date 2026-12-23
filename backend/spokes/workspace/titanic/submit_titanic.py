"""Kaggle Titanic 제출 파일 생성.

저장소 루트에서 실행: python -m backend.spokes.titanic.submit_titanic
"""
from pathlib import Path

from backend.spokes.workspace.titanic.app.services.titanic_service import TitanicService

OUTPUT_PATH = Path(__file__).resolve().parent / "submission.csv"


def main() -> None:
    service = TitanicService()
    service.preprocess()

    # 교차검증 점수(모델 선택용)가 가장 높은 전략을 고릅니다. 동점이면 등록 순서가 앞선 전략입니다.
    scores = service.learning()
    best_name = max(scores, key=scores.get)
    best = next(s for s in service.strategies if s.name == best_name)

    service.modeling(best)
    service.postprocessing()
    rows = service.submit(OUTPUT_PATH)

    for name, score in sorted(scores.items(), key=lambda item: -item[1]):
        print(f"{name:20s} {score:.4f}")
    print(f"selected: {best_name}")
    print(f"saved: {OUTPUT_PATH} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
