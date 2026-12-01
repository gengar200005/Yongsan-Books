# 동빙고 어린이 영어도서관 장서 확인

2026-12-01 확인. 용산구 공식 안내에는 명칭 **동빙고 어린이 영어도서관**, 개관일 2026-10-28, 장서 6,565권, 이촌로 358 1층, 전화 02-749-4370~1이 표시된다. 구립 자료검색에서 사용하는 기관 선택값은 기존 수집 기록의 `YT`이고 기관 소개 페이지의 `smallLibIdx=41`은 소개 페이지 번호다. 서빙고동 작은도서관은 별도 기관이다. [용산구 도서관 안내](https://www.yslibrary.or.kr/small/smallLibDetail.do?smallLibIdx=41)

`verified-holdings.tsv`의 ISBN 4개는 모두 52,877종 기준 장서에 동빙고 소장처가 있다. 이번에 새로 확보한 공식 소장 행은 0개다. 표의 확인은 11월 업데이트 디렉터리에 보존한 기존 공식 검색 기록을 옮긴 것이다. 대출 상태와 소장 전체 범위는 별도 확인이 필요하다.

## 공개 자료 확인

- 구립 신착자료검색에서는 도서관, KDC 분류, 1주·1개월·3개월을 선택할 수 있다. 기존 조사에서 동빙고·전체 KDC·3개월 선택 시 2026-09-02 이후 등록 결과 6,493건을 기록했다. 이는 보유 권수나 고유 영어판 ISBN 수와 집계 단위가 다르다. 이번에는 검색 양식이 열렸으나 동빙고 결과 및 '엑셀목록저장' 파일을 확보하지 못했다. 검색 도구에 결과 URL이 로드되지 않았고 직접 HTTP 요청은 연결되지 않았으며 브라우저 연결 승인은 시간 초과되었다. [검색 양식](https://www.yslibrary.or.kr/small/menu/10179/program/30076/searchNew.do) · [동빙고 3개월 결과](https://www.yslibrary.or.kr/small/menu/10179/program/30076/searchNewResultList.do?searchType=NEW&searchCategory=ALL&searchLibrary=YT&searchKdc=ALL&searchPeriod=3M)
- 구립 인기자료 기본 목록은 등록번호와 청구기호, ISBN을 제공하지만 확인한 기본 페이지에는 동빙고 행이 없었다. 동빙고 선택 결과는 이번 환경에서 조회하지 못했다. 기관이 선택된 결과를 받을 수 있다면 ISBN별 추가 소장 확인 경로로 쓸 수 있다. [구립 인기자료](https://www.yslibrary.or.kr/small/menu/10180/program/30077/loanBestList.do)
- 정보나루 공개 원본 18곳의 기관명·코드, 정보나루 참여 페이지 및 검색 결과에서 동빙고 CSV나 기관 코드를 확인하지 못했다. 참여 페이지의 동적 데이터까지 이번 환경에서 확인하는 데 제약이 있었다. 책이음 2026-12-01 기관 목록에는 동빙고가 등재되어 있다. [정보나루 참여 목록](https://www.data4library.kr/libDataL) · [책이음 기관 목록](https://books.nid.naver.com/libraries-search?env=pc)
- 공식 개관 구입계획은 제목이 기재된 4,191행, 계획수량 6,568권이며 임시 번호를 제외한 유효 고유 ISBN-13은 기존 조사에서 4,094개로 집계했다. 당해 엑셀에서 기존 소장 확인 4종의 ISBN은 발견되지 않았다. 구입계획 ISBN은 구립 단건 조회 후보로 사용할 수 있다. [나라장터 구입계획 첨부](https://www.g2b.go.kr/pn/pnp/pnpe/UntyAtchFile/downloadFile.do?bidPbancNo=R26BK01665960&bidPbancOrd=002&fileSeq=3&fileType=&prcmBsneSeCd=01)
- 구입 과업지시서 4·5·10절에는 95% 이상 납품 조건, 승인 후 품절 자료 대체 및 납품·미납·대체 목록의 별도 제출이 명시된다. 계약 공개 자료를 옮긴 페이지에서 2026-11-17 개관도서 구매 2차 계약도 찾았다. 최종 검수 목록, 등록된 MARC 및 2차 품목별 목록의 공개 파일은 확보하지 못했다. [나라장터 과업지시서](https://www.g2b.go.kr/pn/pnp/pnpe/UntyAtchFile/downloadFile.do?bidPbancNo=R26BK01665960&bidPbancOrd=002&fileSeq=2&fileType=&prcmBsneSeCd=01) · [공개 계약 기록 전재](https://todayjiwon.co.kr/procurement/contracts/23361fbf-4b08-4c53-b3cf-5edcb52ec0b7)

## 검색 수집 재개

1. [구립 신착자료검색](https://www.yslibrary.or.kr/small/menu/10179/program/30076/searchNew.do)에서 동빙고, 전체 KDC, 3달 이내를 선택한다. 검색 시각과 화면에 표시된 시작일·건수·페이지당 건수를 기록한다. '엑셀목록저장'으로 내려받은 파일이 있으면 검색 결과와 첫 행·마지막 행·건수를 대조한다.
2. 엑셀 범위가 일부이거나 내려받기 어렵다면 결과 1쪽부터 공식 페이지 이동으로 수집한다. 페이지 번호, 행 순서, 상세 URL과 등록번호를 보관하고 마지막 완료 페이지 다음부터 재개한다. 하루가 지나 검색 기간이 달라지면 경계 페이지를 다시 수집해 등록번호 중복을 확인한다. 기존 소장 확인 4종에는 페이지 번호 기록이 없으므로 첫 페이지부터 시작한다.
3. 기간 바깥 자료나 목록에 표준번호가 없는 자료는 [구립 통합자료검색](https://www.yslibrary.or.kr/small/menu/10178/program/30075/searchSimple.do)에서 ISBN이나 제목으로 찾아 동빙고 소장 상세에서 청구기호와 등록번호를 확인한다. 원본이 한국어 대체표제를 쓰면 원문 표제를 그대로 기록하고 동일 인쇄 ISBN의 외부 서지·본문 언어를 추가로 확인한다.
4. `verified-holdings.tsv`에서 `recorded_on`은 소장 증거를 확인한 날짜, `catalog_url`은 증거가 나온 검색 또는 상세 페이지다. 결과 위치는 `result_page`, `result_row`, 소장 정보는 `registration_number`, `call_number`에 적는다. 여러 실물에 동일 ISBN이 붙으면 등록번호별 근거는 보존하고 앱에는 해당 ISBN의 소장처를 한 번만 추가한다. 제목·저자·출판사·권차가 서로 충돌하거나 세트용 ISBN만 있는 행은 소장 추가 전 개별 판본을 확인한다.
5. 일괄 검색 결과의 확보가 계속 어렵다면 도서관에 기준일이 표시된 현행 장서 CSV 또는 MARC 공개 가능 여부를 확인할 수 있다. 품목별 검수 목록이 제공되면 실제 입수 확인에 활용하고, 최신 소장 범위는 구립 목록 또는 도서관이 제공한 현행 장서 자료로 확인한다.

## 다른 다섯 기관

`other-library-coverage.tsv`는 2026년 11월 정보나루 원본 및 12월 검증 보고서에서 확인한 기관 범위다. 원본에는 언어 필드와 MARC가 없고, 도서관별 검증은 부모 디렉터리의 `validation-report.json` 및 판정 파일에서 계속 추적할 수 있다. 최신 검증 집계에서 이 기관들의 수록으로 확정된 영어판은 0종이다. 미확정 ISBN의 본문 언어와 동일 판본 여부는 계속 조사할 수 있다. [용산구 구립 통합검색](https://www.yslibrary.or.kr/dream/menu/10102/program/30037/searchSimple.do)
