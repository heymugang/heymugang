# CCTV 추가 배분 추천 원본 데이터

서울시 CCTV 1,000대 추가 배분 추천에 쓰는 원본 데이터입니다. 파일 내용은 원본과 같으며(MD5 일치) 가공하지 않았습니다.
필터링·필드 매핑(영어 snake_case)은 `backend/spokes/workspace/seoul/use_cases/services`에서 합니다. 탐색 결과와 전처리 계획은 [EDA.md](EDA.md)에 있습니다.

복사일: 2026-12-18

| 파일 | 원본 파일명 | 출처 | 기준일 | 인코딩 | MD5 |
| --- | --- | --- | --- | --- | --- |
| `crime_in_seoul.csv` | 경찰청 서울특별시경찰청_경찰서별 5대범죄 발생 검거 현황_20251231.csv | 경찰청 서울특별시경찰청 (공공데이터포털) | 2025-12-31 (2025년) | CP949 | `582b5bbf80753e195d52da43b9a319b9` |
| `cctv_in_seoul.xlsx` | 서울시 자치구 (범죄예방 수사용) CCTV 설치현황('26.6.30 기준).xlsx | 서울특별시 (서울 열린데이터광장) | 2026-06-30 | XLSX | `44d749a6c481038b6c1a5ca00ab51f81` |
| `pop_in_seoul.csv` | 주민등록 세대 및 인구 (성별_연도별_동별) 통계.csv (같은 이름의 .zip 안 단일 파일) | 서울특별시 주민등록 통계 (서울 열린데이터광장) | 2025년 (1991~2025 수록) | UTF-8-SIG | `f1914ec461f68521c67cdc0ad64ce11a` |

## 출처 URL
- 범죄: https://www.data.go.kr/data/15054738/fileData.do
- CCTV: https://data.seoul.go.kr/dataList/OA-21097/F/1/datasetView.do
- 인구: https://data.seoul.go.kr/bsp/wgs/dataView/data300View/108.do
- 경찰서 → 자치구 매핑 참고(경찰서 주소): https://www.smpa.go.kr/user/nd43063.do

## seoul_municipalities_geo_simple.json (지도 시각화용 자치구 경계)
- 내용: 서울시 25개 자치구 경계 GeoJSON(FeatureCollection, Polygon 25개). 속성 `code`, `name`(자치구명, 25개가 `district_model.DISTRICTS`와 같음), `name_eng`, `base_year`(2013)
- 원천: 통계청(KOSTAT) 센서스용 행정구역경계, 2013 — http://sgis.kostat.go.kr/statbd/statbd_03.vw
- 가공·배포: southkorea/seoul-maps (Lucy Park 외), Visvalingam 5% 단순화본
  - 파일: https://raw.githubusercontent.com/southkorea/seoul-maps/master/kostat/2013/json/seoul_municipalities_geo_simple.json
  - 저장소: https://github.com/southkorea/seoul-maps
- 라이선스: seoul-maps README의 License 항목에 "Apache v2.0"으로 표기(저장소에 별도 LICENSE 파일은 없음). 원천 KOSTAT 데이터는 southkorea-maps README에 "Free to share or remix"로 표기
- 받은 날: 2026-12-18 · MD5 `2ec8ca9589fc79e4add6e98558f6449a` · 원본 그대로 사용(무변경)
- 참고: 2013년 경계이지만 서울시 25개 자치구 체계는 1995년 이후 바뀌지 않았습니다. 배경은 단색이며, OpenStreetMap 타일(© OpenStreetMap contributors, ODbL)은 정책상 Referer 를 보낼 수 있는 환경에서만 씁니다(`backend/spokes/workspace/seoul/README.md` 08 참고).

## crime_in_seoul.csv
- 컬럼: `구분`(경찰서), `죄종`, `발생검거`, `건수` — 310행 = 경찰서 31개 × 5대 범죄 × 발생/검거
- 경찰서 31개는 소재지 기준으로 자치구 25개에 매핑합니다([EDA.md](EDA.md) 2장).
- 죄종 표기가 섞여 있습니다: 성북·종암·양천·방배·도봉은 `강간`, 나머지는 `강간,추행`.

## cctv_in_seoul.xlsx
- 시트 1개, 3행 머리글(제목·단위 행 포함), 자치구 25개(5~29행)
- 컬럼: `순번`, `구분`(자치구), `2015년` ~ `2025년`, `2026.6월` — 연도별 **누적** 대수
- `계` 행은 `=SUM()` 수식입니다(캐시값 없이 읽으면 수식 문자열).
- 범위: 자치구 CCTV 통합관제센터에 연계된 범죄예방 수사용 CCTV(미연계 제외)

## pop_in_seoul.csv
- 머리글 2행: 1행 한글(`통계연도`, `구명`, `동명`, `세대수`, `인구수`, `남자인구수`, `여자인구수`, `행정동코드`), 2행 영문 코드
- 사용 행: `통계연도 == 2025` 이고 `동명 == "계"` 이고 `구명 != "계"` → 자치구 25행
- 제외 행: 서울 전체 합계(`구명 == "계"`), 동별 상세 행(`동명 != "계"`)
- 2025년 자치구 합계 인구 9,579,177명 = 서울 전체 합계 행과 일치
