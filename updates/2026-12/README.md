# 2026년 12월 영어판 장서 검증

도서관 정보나루의 2026년 11월 장서 대출목록 18개 원본을 원본 ZIP의 매니페스트와 대조했다. 원본 범위는 1,163,012행이다. 이 자료에는 본문 언어와 MARC 필드가 없다. 장서 기록은 수집 시점의 소장 근거다. 현재 대출 상태는 별도 조회가 필요하다.

청파어린이영어도서관과 용암어린이영어도서관의 이전 보류 목록 276건과 259건을 먼저 검토했다. 새 목록에는 이전 후보와 두 기관의 한글·한자·가나 표기가 있는 제목도 포함했다. 제목 표기는 검색 순서에만 썼다. ISBN 체크섬, 단권 여부, 양의 소장 수량을 확인한 뒤 판본 근거를 대조했다.

## 결과

검증한 두 우선 기관의 이전 후보 판정이다.

| 기관 | 이전 후보 | 신규 확정 | 보류 | 제외 |
| --- | ---: | ---: | ---: | ---: |
| 청파어린이영어도서관 | 276 | 138 | 138 | 0 |
| 용암어린이영어도서관 | 259 | 117 | 141 | 1 |

전체 18개 원본에서 신규 ISBN 292종과 신규 ISBN 소장 310건, 기존 ISBN 소장 2건을 확정했다. 청파는 이전 목록에 없던 한글·영어 병기 제목 `뮬란 = Mulan`을 포함해 신규 139종이다. 용암은 신규 117종과 기존 판본 소장 1건을 확정했다.

## 판정

- **확정 유지·기존 판본 소장 추가**는 정규화한 ISBN과 호환되는 제목에 저자, 이미 소장으로 기록된 타 기관의 공식 CSV 출판사, 또는 외부 판본 근거가 맞는 경우다. 같은 목록에 충돌하는 제목·저자·출판사·권차가 있거나 기존 카탈로그에서 ISBN이 중복되면 보류한다.
- **신규 추가**는 정확한 인쇄 ISBN의 영어 본문, 언어 코드, 영문판 판권 또는 동일 판본 서지를 근거로 한다. 출판사와 도서관 서지, 출판사 자료를 제공하는 서점의 판본별 언어 표시를 비교했다. 제목·저자·출판사·권차를 사용할 수 있는 범위에서 대조했다.
- **보류**는 판본에 관한 근거가 없거나 서지 항목이 충돌하는 경우다. 집계에는 본문 언어를 아직 검증하지 않은 전체 ISBN이 포함된다.
- **제외**는 명시적으로 확인된 비영어·이중언어·영어 본문이 없는 판본, 세트 ISBN, ISBN 또는 소장 수량이 모호한 자료, 자료 유형상 책이 아닌 경우다. 유효 ISBN이 없는 행은 원본 통계에 집계된다.

기존 소장은 보류·제외 판정이 있거나 이번 원본에 누락된 경우에도 유지한다. 신규 ISBN은 AR·Lexile 미확인 값으로 기록하며 기존 판본 정보는 패치에서 수정하지 않는다.

## 근거와 결과

| 파일 | 용도 |
| --- | --- |
| `edition-evidence.csv` | 요청 회귀 3종, 출판사와 판본 언어를 대조한 Campbell 및 다산 영문판 |
| `priority-edition-evidence.csv` | 청파·용암 ISBN과 영어 판본 서지의 비교 기록 |
| `other-edition-evidence.csv` | 국내 영어판 및 한국어 번역·이중언어·무문자 판본 근거 |
| `lookup-edition-evidence.csv` | 두 우선 기관과 나머지 기관에서 확인한 추가 판본 서지 |
| `marc/public-catalog-supplement-evidence.csv` | 공공도서관 판본 5건과 추가 검토 2건의 ISBN·본문 언어·출판 정보 |
| `prior-priority-candidates.csv` | 이전 갱신에서 보류한 청파 276건과 용암 259건 |
| `priority-decisions.csv` | 두 우선 기관의 후보 판정과 CSV 출처 위치 |
| `validation-report.json` | 원본 18개의 매니페스트 정보, 기관별 판단 사유와 집계 |
| `holdings-patch.json` | ISBN별 기존 소장처 추가와 새 판본. 적용할 기존 장서의 SHA-256 포함 |
| `REVIEW_DIR/institution-decisions.csv` | 18개 기관의 모든 유효 ISBN 판정. 전체 행 단위 근거 조회용이며 아래 명령으로 생성 |

판정 CSV의 `source_line`은 해당 CSV 레코드가 끝나는 물리 줄이다. `source_rows`는 동일 기관·정규화 ISBN에 연결된 원본 레코드 수다. `prior_candidate`가 1이면 기존 우선 후보이며 `han_or_hangul_title`이 1이면 한글·한자·가나가 제목에 들어 있다.

별도 근거를 보완할 때는 ISBN·공식 제목·저자·출판사·언어·출처 URL·출처 설명을 추가한다. `catalog_title`은 공식 판본에 대응하는 원본의 다른 제목 표기를 직접 확인했을 때 사용하고, 필요한 경우 `institution`에 기관 코드 또는 이름으로 적용 범위를 지정한다. `verified` 또는 빈 상태는 판본 확정 근거로 사용한다. `review`가 있으면 해당 기관의 ISBN을 보류하고 보고서의 `edition_reviews`에 관련 출처별 상태와 서지를 함께 기록한다.

## 다시 실행

Python 3.11 이상이 필요하다. `SOURCE_DIR`은 원본 ZIP을 풀어 `manifest.json`과 `sources`가 있는 폴더를 지정한다. `BASELINE_BOOKS_JSON`은 이 패치를 반영하기 전의 52,877권 장서 파일이다.

```sh
python -B updates/2026-12/inventory.py --source SOURCE_DIR --database REVIEW_DIR/inventory.sqlite
python -B updates/2026-12/reconcile.py --database REVIEW_DIR/inventory.sqlite --books BASELINE_BOOKS_JSON --evidence updates/2026-11/collections/edition-evidence.csv --evidence updates/2026-12/edition-evidence.csv --evidence updates/2026-12/priority-edition-evidence.csv --evidence updates/2026-12/other-edition-evidence.csv --evidence updates/2026-12/lookup-edition-evidence.csv --evidence updates/2026-12/marc/public-catalog-supplement-evidence.csv --prior updates/2026-12/prior-priority-candidates.csv --output RESULT_DIR --review REVIEW_DIR
python -B updates/2026-12/verify_holdings.py --books BASELINE_BOOKS_JSON --output RESULT_DIR --decisions REVIEW_DIR/institution-decisions.csv
```

SQLite 색인은 원본별 검증을 마칠 때마다 저장한다. 같은 매니페스트로 재실행하면 완료한 원본을 읽는 작업을 건너뛴다. 판본 근거만 바뀐 경우 색인을 재사용하고 `reconcile.py`와 `verify_holdings.py`를 다시 실행한다. 전체 원본을 다시 해시 검증할 때는 새 색인 경로를 지정한다.
