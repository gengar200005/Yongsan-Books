# 장서 누락·판본 검증 결과 — 2026-12-02

## 결과

- 기준: `50d8c95941a3dcb10e5669e5ebbe40eac5b4ce12`, 53,169종·65,609 소장 연결.
- 신규 영어판 14 ISBN, 신규판 소장 16연결. 기존 ISBN 소장 연결 1개 추가(용암 `9780060741662`).
- 반영 후 53,183종·65,626 소장 연결. 기존 AR 확인 20,403종 및 모든 기존 책 필드 보존, 기존 소장 삭제 0.
- 기존 미재확인 15,841연결 중 57개를 재확인하여 15,784개로 감소.
- 청파 이전 보류 138→128, 용암 141→136. 신규 확정은 청파10종·용암4종이며 이 중2종은 교육청 용산 소장도 함께 확인.
- 직전 갱신에서 새로 확정한 50개 소장 연결이 증분 재실행 시 다시 보류되던 문제를 해결. 원본의 검증된 대체표제와 앱의 정식 제목을 같은 ISBN 증거가 연결할 때만 확정을 유지한다. 이 규칙으로 기존 소장2건도 추가 재확인했다(57건에 포함).

## 수집과 영어판 근거

기존 청파·용암 보류279행은 고유263 ISBN이다. 이 대상에만 Open Library Books API를20개 단위,14번 호출했다.220개의 판본 메타데이터가 반환되고43개 LCCN을 찾았다. Open Library 메타데이터는 발견용이며 확정 근거로 쓰지 않았다.

LCCN43개 각각의 `https://lccn.loc.gov/{LCCN}/marcxml` 공식 XML을 확보했다. SHA-256을 남기고 기존 엄격 MARC 판정기를 재사용해 020a의 정확한 인쇄판 ISBN, 008/041 언어, leader/자료유형, 제목·저자·출판사·권차를 대조했다. 후보40 ISBN에 근거가 연결되었으며17개가 판본 검증 통과,23개가 서지 충돌로 보류됐다.17개 중 원본 내부 충돌이 남은3개는 신규 장서에 넣지 않았으므로 실제 신규는14개다.

전체 원본을 재다운로드하거나 색인을 다시 만들지 않았다. 기존 18개 원본/1,163,012행 색인을 읽었다. 본문 언어가 불명확한 자료는 영문 제목·해외 ISBN만으로 승인하지 않았다. MARC의 소장 기관은 미국 의회도서관이며 용산 소장은 별도 정보나루 원본행으로 검증했다.

## 제한적 정규화

`reconcile_incremental.py`가 동결된12월 엔진을 명시적으로 감싼다. 기존 엔진과 기존 재현 결과는 수정하지 않는다.

- 실제 원본에서 확인한 시리즈 대괄호 접미만 제거한다: I can read!, Usborne Beginners, Scholastic Reader Level1–3, Developiong Reader Level1–3(원본 오기), First Readers Level1–3, Step into Reading.
- Book&CD, HC/BB, 임의 대괄호, 서로 다른 권차·레벨은 합치지 않는다.
- 라틴 문자 저자명의 악센트 표기 차이 및 출판사의 Inc/Ltd 법인 접미를 정규화한다. 서로 다른 저자 이름이나 출판사 imprint를 일반적으로 동일 취급하지 않는다.
- 원본 내부 충돌, 외부 review, 비영어·이중언어·무문자 판정, 세트/비도서, ISBN충돌은 그대로 차단한다.
- 이미 검증한 exact-ISBN 증거의 `catalog_title`과 canonical title·author가 모두 이어질 때만 다음 증분 실행에서 확정을 유지한다.

## 미반영5기관

| 기관 | 원본행 | 고유 ISBN | 이번 영어 확정 |
|---|---:|---:|---:|
| 용마루어린이도서관 | 14,134 | 13,704 | 0 |
| 원효로제2동 작은도서관 | 9,669 | 9,069 | 0 |
| 작은도서관 꿈꾸는책마을 | 6,378 | 5,334 | 0 |
| 해다올 작은도서관 | 8,298 | 7,902 | 0 |
| 효창동 작은도서관 | 13,224 | 12,492 | 0 |

**검증 영어0종은 실제 영어책0권이라는 뜻이 아니다.** 모든 원본에는 본문 언어/MARC가 없다. 등록그룹 기반 조사우선후보16 ISBN 및 로마자 표제 선별26행을 기록했다. 이 선별은 영어확정이나 한국어제외 판정에 쓰지 않았다. 국내 ISBN의 `The Three Bears`, `The Fizz-Buzz`, `Ouch!`도 발견했으며 제목만으로 채택하지 않았다.

16개 추가 ISBN의 외부 Open Library 배치 전송은 자동승인 검토가 'private local holdings data disclosure'라고 판단하여 거절했다. 입력은 공개 정보나루 원본의 도서 식별자였으나 추가 요청은 중단했다. 해당 후보는 `other-candidates.json`, 원본 규모·출처는 `other-library-review.json`, 국내 ISBN을 포함한 영문표제 검토대상은 `latin-title-screen.json`이다. 이 추가 배치는 수집완료로 계산하지 않았다.

## 검증과 산출물

- 단위/회귀9개 통과: 실제 LOC 표본, 잘못된 언어·전자 carrier·020z 거부, 시리즈접미, 다른 판본·저자·레벨 거부, 근거 없는 영어판 보류, 검증된 대체표제 유지 및 review차단.
- `verify_incremental.py` 통과: 전체 기존 레코드(소장배열 외 모든 필드) 동일, 소장 미삭제, ISBN중복·체크섬, 보고서/행단위 근거/패치 일치, 20,403개 AR 확인 보존.
- 이전 확정 상태(maintained/added_new/added_existing)가 이번에 held로 후퇴한 연결0개.
- 기존 `updates/2026-12/verify_holdings.py`는 Mulan 등이 그 달의 신규패치 안에 있어야 한다는 고정검사라 증분패치에 직접 사용할 수 없다. 기존 동결재현 검증용으로 유지하고 새 일반 증분검증기를 사용한다.

통합 대상:

- `reconcile_incremental.py`, `extract_loc_evidence.py`, `collect_edition_sources.py`, `verify_incremental.py`
- `test_reconcile_incremental.py`, `test_loc_validation.py`
- `priority-held-candidates.json`, `edition-targets.json`
- `cache/manifest.json`, `cache/discovery/*.json`, `cache/loc/*.xml`
- `loc-evidence/loc-evidence.csv`, `loc-evidence/loc-summary.json`
- `final/holdings-patch.json`, `final/validation-report.json`, `final/priority-decisions.csv`, `final/incremental-validation.json`
- `reconfirmed-holdings.json`, `verified-alias-holdings.json`, 미반영기관 검토파일3개

전체 18기관 판정 ledger는 `final-review/institution-decisions.csv`이며 재현 가능한 중간 산출물이다. 새 모듈의 설치 위치는 저장소 `updates/2026-12-completeness/`를 가정한다. 별도 작업공간 테스트만 `YONGSAN_REPO`로 저장소 경로를 지정한다. 새 근거를 재생성하려면:

```sh
python updates/2026-12-completeness/extract_loc_evidence.py --cache updates/2026-12-completeness/cache --targets updates/2026-12-completeness/edition-targets.json --output RESULT/loc-evidence
```

증분 reconcile은 기존6개 근거CSV와 이번 LOC근거CSV를 모두 `--evidence`로 받고 현재운영기준 `books.json`을 `--books`로 받는다. 입력 색인은 기존18개 공식원본이다. 원본 없는 별도일괄정보나 미검증 구립결과를 섞지 않는다.
