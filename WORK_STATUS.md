# 장서 갱신 재개 기록

## 2026-12-02 동빙고 MARC 반영 및 운영 갱신

- 최신 장서 수록은 전체 56,428종, 소장 연결 70,173건, 동빙고 4,550종이다. 기존 AR 확인 20,403종을 보존했다. [장서 반영 PR #5](https://github.com/gengar200005/Yongsan-Books/pull/5) · [공식 상세 이동 및 월간 운영 PR #6](https://github.com/gengar200005/Yongsan-Books/pull/6)
- 공식 MARC 3,391건과 구립 신착 검색 650쪽 6,493건은 [원본 보존본](https://github.com/gengar200005/Yongsan-Books/releases/tag/dongbingo-source-46788682976-1)을 사용한다. 같은 범위를 다시 모을 필요가 없다. 확보한 유효 고유 ISBN 6,003개 중 1,453개는 근거 추가 확인이 필요하다. 동빙고 링크와 출판사 확인 Lexile은 운영 앱에 반영됐다.
- [최종 보고서](updates/runs/2026-12-02-dongbingo-recovery/REPORT.md)에 도서관별 수치, 보류 사유, 시험 실행, 배포 커밋을 기록한다. [월간 워크플로](https://github.com/gengar200005/Yongsan-Books/actions/workflows/catalog-monthly.yml)는 원본 백업을 복원하고 검증된 증분을 검토 브랜치에 보존한다. [재시험](https://github.com/gengar200005/Yongsan-Books/actions/runs/46828661764)은 공식 MARC를 대조한 추가 소장 14건을 검증했다. 자동 PR 생성은 저장소 권한에서 차단되어 [PR #8](https://github.com/gengar200005/Yongsan-Books/pull/8)을 직접 열었다.

## 2026-12-01 판정 배치

- 로컬 작업 사본은 프로젝트 폴더의 `staging/repo`다. Git 이력이 없어 원격 운영 기준의 파일별 blob과 대조했다. 11월 기준본과 원본 ZIP을 보존했다.
- 원격 운영 기준은 `main`의 `fbe980be1bb944035839749c82dcc1a6b661a713`다. 갱신 전 GitHub Pages를 직접 열어 52,877종, AR 확인 20,403종, 14개 도서관을 확인했다.
- 두 Notion 기록에 정보나루 수집 → AR 추정·Lexile 환산 → 별도 AR BookFinder 조회·병합 과정이 있다. 최초 API 인자·언어 규칙은 확인되지 않았다. Drive와 작업 폴더에서 기록에 나온 JSON 백업 세 개는 찾지 못했다.
- 해시와 구조를 검증한 18개 11월 CSV 1,163,012행을 SQLite로 색인했다. 동일 ISBN의 공식·공공 서지 및 출판·유통 서지의 판본·언어를 대조했다. 한글 제목도 포함했다. 충돌 및 검토 상태와 기관별 결정 사유는 별도로 남겼다.
- 최종 판정 자료는 저장소의 `updates/2026-12/`에 있다. 최종 `holdings-patch.json` SHA-256 **b637dd2a34780f8e92a930d41a6112d23f54d491664e154c2ab90c29e71fb805**. 기준본 `staging/baseline-fbe980b-books.json` SHA-256 **707ad32f4a9f81ea3c2bdd003c9ae0dbff2999067cac7c4bf476042d26fdcf54**.
- 판정 배치에서 신규 ISBN 292종의 소장 연결 310건과 기존 ISBN에 추가할 소장 연결 2건을 검증했다. 반영 예상치는 53,169종과 소장 연결 65,609건이다. 신규 판본은 AR·Lexile 미확인이다.
- 청파어린이영어는 기존 우선 후보 276종 중 138종을 채택하고 138종을 보류했다. 후보 밖의 `뮬란 = Mulan`까지 새 판본 139종을 확인했다. 용암어린이영어는 259종 중 117종 채택, 141종 보류, 1종 제외이며, 신규 외 기존 책 소장 1건을 더 확인했다. `Mulan`, `Max and Chaffy`, `In the Sea`의 ISBN 및 해당 소장 기관을 회귀 검증했다.
- 동빙고는 이전 구립 소장 확인 4종을 유지한다. 신착 검색의 도서관 선택 결과 및 엑셀을 확보하지 못했다. 사용자 결정에 따라 확인된 범위로 진행한다. 구립 검색 코드 YT와 정보나루 기관 코드를 구분한다.
- `staging/work-collections/2026-12-inventory.sqlite`가 원본 색인이고 `staging/work-collections/2026-12-final/institution-decisions.csv`가 전수 대조 로그다. 저장소에 넣을 요약 보고서와 판본 근거 파일은 `staging/repo/updates/2026-12`에 있다.

## 클라우드에서 재개하기

12월 작업은 [PR #1](https://github.com/gengar200005/Yongsan-Books/pull/1)에 있다. 이 PR에서 병합 여부, 검증 결과와 해당 커밋을 확인할 수 있다. 자료, 판본 근거, 원본 매니페스트, 장서 생성 코드는 같은 저장소에 들어 있다. 동빙고는 확인된 4종을 기준으로 진행한다.

- GitHub Actions의 `Verify catalog rebuild`가 18개 공식 CSV의 크기와 SHA-256을 확인하고, 기준 커밋에서 장서를 다시 만든 뒤 장서·소장 패치·판정 보고서·우선 후보 판정을 비교한다. 검증을 통과하면 생성물은 실행의 `catalog-verification`에서 받을 수 있다.
- 공식 다운로드가 변경되거나 일시 중단되면 클라우드 작업공간에서 보관된 원본 `Yongsan_Books_Update_Sources_202611.zip`을 사용한다. Git 이력을 포함해 이 릴리스의 커밋을 체크아웃하고, 저장소 루트에서 아래 명령을 실행한다. 원본 ZIP에 같은 해시 검사가 적용된다.

```sh
python -B updates/2026-12/rebuild.py --source-zip /path/to/Yongsan_Books_Update_Sources_202611.zip --output /tmp/verified-december
```

- 브라우저 검사는 1280px 및 360px에서 검색, AR 조건 해제, 도서관 필터, 즐겨찾기, 정렬을 확인한다. 병합하면 GitHub Actions가 Pages의 장서 파일을 병합한 커밋과 바이트 단위로 비교한 후 운영 주소에서 브라우저 검사를 실행한다.
- 실시간 대출 조회의 Cloudflare 배포는 별도 작업이다. 장서 배포만으로 Worker 버전이 바뀌지는 않는다.

## 2026-12-02 장서 완전성 점검 재개

- 운영 후보 수치와 도서관별 결과는 [이번 갱신 보고서](updates/2026-12-completeness/RELEASE_REPORT.md)를 참조한다.
- 구립 신착 검색은 기관 YT, 전체 KDC, 최근 3개월 범위이며 6,493건을 확인했다. 우선 검증한 115쪽과 MARC 100건의 ZIP 및 해시는 [보존 기록](updates/2026-12-completeness/source-archive.json)에 있다.
- 전체 재수집과 MARC 판정은 [GitHub Actions 실행](https://github.com/gengar200005/Yongsan-Books/actions/runs/46788682976)을 확인한다. 작업 중간과 최종 ZIP은 GitHub Releases를 통해 보존한다. 최종 작업 브랜치는 실행 번호가 붙은 `work/dongbingo-result-46788682976`이다.
- 원본 대조는 `python automation/verify_rebuild.py --source-zip <11월 원본 ZIP> --municipal-zip <구립 원본 ZIP>`으로 재현한다. 소장 연결과 기존 AR·Lexile 보존은 `python automation/verify_repository.py`로 검증한다.
- [월간 검토 워크플로](.github/workflows/catalog-monthly.yml)는 매월 2일과 5일 오전 7시 17분 한국시간에 정보나루 새 자료를 조회한다. 구립 신착 수집과 MARC 증분 확인을 거쳐 검토용 초안 PR을 만들고, 확인한 원본과 수집 체크포인트를 GitHub Releases에 보존한다. GitHub Actions에 PR 생성 권한이 필요하다.

- 전체 검색 창 수집 실행이 성공하면 [후속 검토 워크플로](.github/workflows/catalog-recovery-review.yml)가 현재 main에 대한 추가분만 판정하고 검증한 뒤 초안 PR을 연다. 기존 소장 보존과 도서관별 출처 보고서를 포함한다.

- [동빙고 신착 검색 전체 대조](updates/runs/2026-12-02-dongbingo-window/REPORT.md)에서 650쪽 6,493건을 보존했다. 유효 고유 ISBN 6,003개 중 앱 수록 1,390종이다. 원본 ZIP을 받아 재현할 때는 `verify_rebuild.py`에 `--release-dir updates/runs/2026-12-02-dongbingo-window`를 추가한다. 동빙고 신규 판본의 MARC 검증은 후속 실행에서 진행한다.
