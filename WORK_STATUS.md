# 장서 갱신 재개 기록

## 2026-12-01 판정 배치

- 로컬 작업 사본은 프로젝트 폴더의 `staging/repo`다. Git 이력이 없어 원격 운영 기준의 파일별 blob과 대조했다. 11월 기준본과 원본 ZIP을 보존했다.
- 원격 운영 기준은 `main`의 `fbe980be1bb944035839749c82dcc1a6b661a713`다. 갱신 전 GitHub Pages를 직접 열어 52,877종, AR 확인 20,403종, 14개 도서관을 확인했다.
- 두 Notion 기록에 정보나루 수집 → AR 추정·Lexile 환산 → 별도 AR BookFinder 조회·병합 과정이 있다. 최초 API 인자·언어 규칙은 확인되지 않았다. Drive와 작업 폴더에서 기록에 나온 JSON 백업 세 개는 찾지 못했다.
- 해시와 구조를 검증한 18개 11월 CSV 1,163,012행을 SQLite로 색인했다. 동일 ISBN의 공식·공공 서지 및 출판·유통 서지의 판본·언어를 대조했다. 한글 제목도 포함했다. 충돌 및 검토 상태와 기관별 결정 사유는 별도로 남겼다.
- 최종 판정 일체는 **로컬** `staging/repo/updates/2026-12/`에 있다. 최종 `holdings-patch.json` SHA-256 **b637dd2a34780f8e92a930d41a6112d23f54d491664e154c2ab90c29e71fb805**. 기준본 `staging/baseline-fbe980b-books.json` SHA-256 **707ad32f4a9f81ea3c2bdd003c9ae0dbff2999067cac7c4bf476042d26fdcf54**.
- 판정 배치에서 신규 ISBN 292종의 소장 연결 310건과 기존 ISBN에 추가할 소장 연결 2건을 검증했다. 반영 예상치는 53,169종과 소장 연결 65,609건이다. 신규 판본은 AR·Lexile 미확인이다.
- 청파어린이영어는 기존 우선 후보 276종 중 138종을 채택하고 138종을 보류했다. 후보 밖의 `뮬란 = Mulan`까지 새 판본 139종을 확인했다. 용암어린이영어는 259종 중 117종 채택, 141종 보류, 1종 제외이며, 신규 외 기존 책 소장 1건을 더 확인했다. `Mulan`, `Max and Chaffy`, `In the Sea`의 ISBN 및 해당 소장 기관을 회귀 검증했다.
- 동빙고는 이전 구립 소장 확인 4종을 유지한다. 신착 검색의 도서관 선택 결과 및 엑셀을 확보하지 못했다. 사용자 결정에 따라 확인된 범위로 진행한다. 구립 검색 코드 YT와 정보나루 기관 코드를 구분한다.
- `staging/work-collections/2026-12-inventory.sqlite`가 원본 색인이고 `staging/work-collections/2026-12-final/institution-decisions.csv`가 전수 대조 로그다. 저장소에 넣을 요약 보고서와 판본 근거 파일은 `staging/repo/updates/2026-12`에 있다.

## 중단 지점과 재개

최종 패치를 생성한 후 Windows 작업환경이 오프라인이 되었다. 이 브랜치에는 병합 도구와 재개 기록만 있다. 운영 main 갱신 및 신규 배포는 아직 수행되지 않았다.

1. 작업 사본 또는 백업에서 `updates/2026-12/`를 확보한다. 두 SHA-256과 원격 main의 최신 상태를 먼저 확인한다. 다른 사람의 변경이 생겼으면 해당 변경을 보존하고 다시 대조한다.
2. 이 브랜치의 `updates/2026-12/apply_update.py`와 로컬의 근거·판정 파일을 같은 체크아웃에서 사용한다. 파이썬 바이트코드 캐시, 원본 ZIP, 대형 중간 산출물은 커밋에서 제외한다.
3. 원본 판정과 생성물을 재검증한다. 아래 명령의 상대경로는 프로젝트 폴더를 기준으로 한다.

```powershell
python -B staging/repo/updates/2026-12/verify_holdings.py --books staging/baseline-fbe980b-books.json --output staging/repo/updates/2026-12 --decisions staging/work-collections/2026-12-final/institution-decisions.csv
python -B staging/repo/updates/2026-12/apply_update.py staging/baseline-fbe980b-books.json staging/repo/books.json
```

4. 독립적으로 이전 52,877개 레코드의 ISBN, 기존 소장처, AR·Lexile·퀴즈·단어 수 및 나머지 필드 보존을 확인한다. 신규 ISBN, 소장, 대표 판본과 각 근거의 일치를 확인한다. 대출 Worker 모의 검증과 실서버 검증은 구분한다.
5. `catalog.js`의 자료 버전 및 `index.html`의 스크립트 버전을 함께 갱신하고 기존 브라우저 검사를 다시 실행한다. 기존 계정 간 즐겨찾기 혼합은 수정되지 않았다.
6. 검증 통과 후 원격 커밋·푸시하고 Pages 배포의 커밋과 운영 화면을 확인한다. 신규 ISBN·제목, AR 조건 해제, 도서관 필터, 동빙고 안내, 정렬·즐겨찾기 및 좁은 화면을 확인한다.
