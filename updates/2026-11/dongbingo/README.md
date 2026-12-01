# 동빙고 어린이 영어도서관 소장 확인 표본

확인 기준일은 2026-12-01이다. 제공된 `coverage_audit.json`의 `dongbinggo.verified_holdings_samples`에 기록된 구립 검색 소장 표본 4종을 옮겼다. ISBN-13 체크섬, 제목, 저자를 동일 ISBN 서지와 대조했다. Fly Guy 두 종의 언어는 도서관 서지의 English 표시로, Bluey 두 종은 해당 ISBN으로 판매되는 영국판 영어 그림책의 서지와 영어 본문 미리보기로 확인했다. 조달 개관 구입 계획 엑셀의 전체 시트를 동일 ISBN으로 대조했으며 네 ISBN에 해당하는 행은 없었다.

- [용산구 공식 도서관 소개](https://www.yslibrary.or.kr/small/smallLibDetail.do?smallLibIdx=41)
- [용산구 신착자료검색 3개월, 동빙고 YT](https://www.yslibrary.or.kr/small/menu/10179/program/30076/searchNewResultList.do?searchType=NEW&searchCategory=ALL&searchLibrary=YT&searchKdc=ALL&searchPeriod=3M)
- [용산구 작은도서관 통합자료검색](https://www.yslibrary.or.kr/small/menu/10178/program/30075/searchSimple.do)

공식 소개의 보유 6,565권은 실물 장서 규모다. 조사 기록에 있는 6,493건은 2026-09-02부터 시작한 당시 신착자료 3개월 검색 결과이며 고유 영어 ISBN 수와는 집계 단위가 다르다. 이번 표본 파일에는 구립 검색에서 ISBN과 청구기호가 기록된 네 종을 담았다. 이번 확인에서 신착 결과 URL은 검색 도구로 열리지 않았고, 직접 HTTP 요청은 연결 접근 권한이 거부되었으며, 별도 Edge 연결은 승인 대기 중 시간이 초과되었다. 표본의 실시간 대출 가능 여부는 구립 소장 상세에서 확인한다.

정보나루 참여 재점검에서 명칭 검색으로 동빙고 항목을 찾지 못했다. 정보나루 공식 참여 목록은 동적으로 불러오며 검색 도구에서는 목록 행을 가져오지 못했다. 12월 수집 변동 공지에도 동빙고 항목이 없었다. 2026년 11월 원본 18곳과 기존 대조 기록상의 확인 범위에서는 동빙고 참여 및 기관 코드를 확인할 수 없다. 현재 연결은 용산구 공식 검색 코드 `YT`를 사용한다.

- [정보나루 참여 도서관](https://www.data4library.kr/libDataL)
- [정보나루 2026년 12월 데이터 수집 중단 및 변동 기관 공지](https://www.data4library.kr/noticeV?cn=255)

적용 시 `holdings.json`의 ISBN과 기존 앱 레코드를 대조해 동빙고 소장처를 추가한다. 네 ISBN 모두 기존 앱에 있다. Bluey 두 종은 기존 표시 제목 `Bluey:`를 표본의 판본별 전체 제목으로 보완할 수 있다. 대출 조회는 공식 통합검색에서 해당 ISBN의 동빙고 소장 상세를 열어 확인할 수 있도록 연결한다. 앱에서 동빙고 자료 범위를 부분 수록으로 표시한다.
