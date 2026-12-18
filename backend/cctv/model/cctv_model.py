from typing import Literal

from pydantic import BaseModel


# API 계약: 필드명은 영어 snake_case 이며, frontend/lib/cctv-types.ts 의 TypeScript 타입과 1:1 로 같아야 합니다.
# 필드를 바꿀 때는 Service 매핑과 TS 타입을 함께 고칩니다.


# 자치구 한 곳의 정제·병합 결과 (CCTV 2026-06-30 누적, 범죄·인구 2025년)
class DistrictData(BaseModel):
    district: str
    police_stations: list[str]  # 소재지 기준으로 이 구에 매핑된 경찰서
    cctv_count: int  # 2026년 6월 누적 설치 대수
    population: int  # 2025년 주민등록 인구
    crime_count: int  # 2025년 5대 범죄 발생 건수 합계
    arrest_count: int  # 2025년 5대 범죄 검거 건수 합계(전년도 이전 발생분 검거 포함 가능)
    murder_count: int
    robbery_count: int
    sexual_assault_count: int
    theft_count: int
    violence_count: int


# 원본 데이터 한 개의 진단 결과
class SourceDiagnosis(BaseModel):
    source: Literal["cctv", "crime", "population"]
    file_name: str
    reference_date: str
    source_url: str
    raw_row_count: int  # 원본에서 읽은 행 수
    used_row_count: int  # 정제 후 사용한 행 수
    missing_count: int  # 사용한 행의 결측 셀 수
    duplicate_count: int  # 사용한 행의 키 중복 수


# GET /cctv 응답 스키마
class CctvSummary(BaseModel):
    district_count: int
    cctv_total: int
    crime_total: int
    population_total: int
    sources: list[SourceDiagnosis]
    districts: list[DistrictData]


# POST /cctv 요청·응답 스키마는 allocation_request.py, allocation_result.py 에 있습니다.
