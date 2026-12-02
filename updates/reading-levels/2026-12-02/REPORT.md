# 용산 영어책 탐색기 AR·Lexile 점검

기준일은 2026년 12월 2일이다. 시작 시점 main은 `ffbaf4e5d55e11e80c901ac134215c2ebcd4982c`다. 전후 장서 56,428종과 소장처 연결 70,173건은 동일하다. 공식 점수 추가 및 기존 점수 변경은 0건이다. 앱에 출처 구분과 Lexile 필터를 반영하고, 월간 워크플로에 신규 ISBN 읽기 수준 검토를 연결했다.

| 항목 | 작업 전 | 작업 후 | 증가분 |
| --- | ---: | ---: | ---: |
| 전체 장서 | 56,428 | 56,428 | 0 |
| 기존 AR 확인 | 20,403 | 20,403 | 0 |
| 판본 참조 AR | 0 | 0 | 0 |
| 추정 AR | 32,406 | 32,406 | 0 |
| AR 미확인 | 3,619 | 3,619 | 0 |
| 출판사 ISBN 확인 Lexile | 7 | 7 | 0 |
| 판본 참조 Lexile | 0 | 0 | 0 |
| 기존 환산 Lexile | 45,085 | 45,085 | 0 |
| Lexile 미확인 | 11,336 | 11,336 | 0 |
| 동빙고 AR 확인율 | 17.91% | 17.91% | 0%p |
| 동빙고 Lexile 공식 확인율 | 0.066% | 0.066% | 0%p |

AR 확인 20,403종은 기존 BookFinder 분류와 퀴즈 번호를 보존한 수치다. 스크래핑 결과 원본이 없어 개별 ISBN 조회 응답까지 재확인하지 못했다. Lexile 45,085종은 제작 기록상 AR 기반 환산이며 개별 측정 출처가 없다. 두 수치는 같은 책을 포함할 수 있다. [도서관별 전수 집계 및 검증 결과](audit-summary.json)

## 복원한 자산

- GitHub main의 장서, AR 플래그·퀴즈 번호, 출판사 Lexile 7건, 검토 스크립트, 월간 자동화, 구립 MARC 원본과 미 의회도서관 캐시를 재사용했다.
- 두 Notion 기록에서 Claude의 AR 추정 → Lexile 환산 → BookFinder ISBN 조회 → 결과 병합 순서와 당시 주소·화면 선택자를 확인했다. 기존 추정 프롬프트 전문, 병합 전 스크래핑의 성공·실패 원본은 복원하지 못했다. Drive에서 백업 파일명 세 개를 각각 조회했으나 일치하는 파일이 반환되지 않았다. [프로젝트 개요](https://app.notion.com/p/33e14f343a568143a8f7efa3bdf92e78) · [인수인계](https://app.notion.com/p/33e14f343a5681d8a3a9fecb61bb9c2c)
- 이전 Netlify의 `books.json` 52,810종을 확보했다. 현행 확인 AR 중 유효 ISBN과 제목·저자까지 일치하는 20,403종을 기존 추정 평가에 사용했다. [이전 배포 장서](https://visionary-kashata-a527e4.netlify.app/books.json)

## 기존 추정 정확도

아래 오차는 과거 기록의 추정 AR에서 현재 확인 AR을 뺀 값이다. 표본은 기존 공식 확인이 가능했던 도서로 구성되어 미확인 도서까지 대표하는 무작위 표본과는 차이가 있다. 독립적인 Lexile 평가는 현재 공개 앱에서 출판사 확인값 7건이 모두 기존 환산값이 없는 ISBN에 해당해 비교 가능한 쌍을 찾지 못했다.

| 확인 AR 구간 | 비교 수 | 평균 절대 오차 | 중앙 절대 오차 | 0.3 이내 | 0.5 이내 | 1.0 이내 | 평균 편향 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 전체 | 20,403 | 0.991 | 0.8 | 24.44% | 37.28% | 62.60% | −0.627 |
| 1.0 미만 | 493 | 0.623 | 0.6 | 28.40% | 45.84% | 85.80% | +0.608 |
| 1.0~3.5 | 9,831 | 0.718 | 0.6 | 31.37% | 47.06% | 75.50% | −0.310 |
| 3.5 초과~6.0 | 8,784 | 1.147 | 1.0 | 19.32% | 30.21% | 53.19% | −0.859 |
| 6.0 초과 | 1,295 | 2.153 | 2.0 | 5.10% | 7.80% | 19.77% | −1.926 |
| 관심 연령 LG | 13,612 | 0.935 | 0.8 | 25.31% | 38.60% | 64.03% | −0.646 |

전체 과소평가 14,194종, 과대평가 5,466종, 일치 743종이다. Lexile 200~500L은 공식 확인 2종과 기존 환산 10,404종으로 구분된다. AR 1.0~3.5는 확인 9,831종 및 추정 18,792종이다. 저학년 전체 장서의 분모를 정할 수 있는 독립적인 대상 연령 메타데이터는 없으므로 이 구간별 수를 대신 제시한다.

## ISBN 및 500종 시험

현행 유효 정규 ISBN 중복은 0건이다. 전체 장서 안에서 제목·저자가 일치하는 다른 확인 AR ISBN 후보는 1,363종이었다. 500종 중 16종이 해당했다. 기존 장서에는 후보 ISBN의 퀴즈 번호 독립 확인이나 동일 본문 증명이 없어서 공식·판본 참조 승계는 0건으로 유지했다.

고정 시드로 동빙고 130종, 청파 어린이영어 155종, 용암 어린이영어 189종을 포함했다. 선호 시리즈 40종, 리더스 제목 표식 41종, 챕터북 표식 46종, 그림책 표식 55종, 논픽션·주제 분류 71종, 저학년 후보 315종, 기존 값 보유 393종과 읽기 수준 원본값 없음 107종이 포함됐다. 범주는 서로 겹치며 제목·장르 표식은 검토용이다. 표본의 확인 AR 부족은 322종, 공식 Lexile 부족은 499종이다. [표본 ISBN](pilot-isbns.tsv)

| 출처 | 재사용 레코드 | 표본 ISBN 일치 | 신규 AR 순기여 | 신규 Lexile 순기여 | 실시간 요청 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 용산 구립 보관 MARC | 3,391 | 20 | 0/322 | 0/499 | 0 |
| 미국 의회도서관 보관 MARC | 42 | 0 | 0/322 | 0/499 | 0 |
| BookFinder, BookGuide, MetaMetrics, 기타 출판·서지 서비스 | — | — | 미측정 | 미측정 | 대량 조회 미실행 |

구립 MARC 원본에 521·526이 없었다. 의회도서관의 521 11건은 연령·학년·독서 단계였고 526은 없었다. 보관 자료는 표본 500종 전체의 조회 응답으로 해석할 수 없으므로 각 서비스 자체의 확보율, 오류·재시도 빈도 및 ISBN 오매칭률은 미측정이다. 표본 중 20종은 정확한 ISBN 대조가 가능했고 점수의 정확성 판정에 들어갈 신규 레코드는 0건이었다. 새 점수 수집과 유료 가입은 진행하지 않았다.

## 외부 경로와 적용 조건

| 경로 | 확인한 범위와 보류 이유 |
| --- | --- |
| Renaissance AR BookFinder 미국·영국 | 공개 검색은 가능하다. 미국과 영국 화면이 동일한 이용약관으로 연결되며 자동 접근과 허가 없는 수집을 제한한다. 기존 스크래퍼를 재가동하지 않았다. 지역별 커버리지 및 결과 교집합은 미측정이다. [미국](https://www.arbookfind.com/) · [영국](https://www.arbookfind.co.uk/) · [약관](https://www.renaissance.com/terms-of-use/) |
| AR BookGuide | 제목·저자·ISBN·퀴즈 번호 검색과 목록 CSV 내보내기 사용법을 확인했다. 공개 앱 재게시 및 학습 권한은 확인하지 못했다. [BookGuide 안내](https://support.renaissance.com/s/article/Getting-Started-with-Renaissance-Accelerated-Reader-Bookguide-1752608667049?language=en_US) |
| MetaMetrics | Find a Book은 이용자 검색용이다. Titles API는 ISBN·내용 조건 조회, 전체 데이터와 변경분 다운로드를 지원하는 라이선스 상품이다. 공개 가격과 용산 ISBN 적중률은 확인하지 못했다. 계약 전에는 예상 수록률과 공개 표시·저장·학습 범위 확인이 필요하다. [Titles API](https://partnerhelp.metametricsinc.com/concept/c_titles_api_overview.html) · [약관](https://www.metametrics.com/terms-of-use/) |
| 해외 도서관 MARC | 미 의회도서관에서는 SRU 및 MARCXML, Columbia·Harvard에서는 공개 서지 덤프 경로를 확인했다. 020의 정확한 ISBN, 526의 AR 프로그램·수준, 521의 명시적 Lexile 증거를 대조해야 한다. CC0 서지에 들어간 제3자 점수 재사용 범위는 별도다. 현재 실행 환경에서 LoC SRU·토론토 단건 시험은 시간 초과였다. [LoC SRU](https://www.loc.gov/standards/z3950/lcserver.html) · [MARC 521](https://www.loc.gov/marc/bibliographic/bd521.html) · [MARC 526](https://www.loc.gov/marc/bibliographic/bd526.html) · [Columbia](https://library.columbia.edu/about/lib-ops/clio-data.html) · [Harvard](https://library.harvard.edu/services-tools/harvard-library-datasets) · [토론토](https://tpl.ca/policies-and-terms-of-use/open-data/) |
| 출판사 | PRH 및 National Geographic Kids의 일부 ISBN 페이지에서 Lexile 표기를 확인했다. PRH API는 ISBN·시리즈를 제공하지만 재게시·학습 권한을 확인하지 못했다. DK의 사이트 약관은 데이터 마이닝을 제한한다. Scholastic 및 HarperCollins 단계는 서지나 연령 참고 후보이며 AR·Lexile 본점수가 아니다. 이번에 해당 경로를 자동 수집에 연결하지 않았다. [PRH 페이지 예](https://www.penguinrandomhouse.com/books/603736/puffins-national-geographic-kids-readers-pre-reader-by-maya-myers/) · [PRH 약관](https://www.penguinrandomhouse.com/terms/) · [PRH API](https://developer.penguinrandomhouse.com/) · [DK 약관](https://dk.com/pages/terms-and-conditions-1) · [Scholastic 약관](https://www.scholastic.com/terms.htm) · [HarperCollins 단계](https://www.icanread.com/levels/) |
| 기타 서지 | Open Library 공개 카탈로그 덤프는 서지 후보·판본 보강에 적합하다. 대량 단건 API 조회 대신 덤프를 제공하며, 동일 작품 그룹만으로 동일 본문은 검증할 수 없다. Google Books는 ISBN 조회를 지원하지만 일반 API 약관에서 허가 없는 영구 복사·DB 구축을 제한한다. [Open Library 이용 안내](https://openlibrary.org/help/faq/using) · [Open Library API](https://openlibrary.org/developers/api) · [Google API 약관](https://developers.google.com/terms) |

## 앱과 월간 운영

확인·판본 참조·모델 추정·기존 추정·미확인 상태를 표현할 수 있게 했고, 기존 추정값과 원본 장서를 보존했다. 공식 출처가 있는 Lexile과 기존 환산값을 카드·상세에서 구분한다. Lexile 출처 및 200~500L 필터는 기존 AR·도서관 조건과 함께 적용한다. 기존 브라우저 테스트에 공식 Lexile과 환산값 검색을 추가했다.

월간 장서 검토가 신규 ISBN을 읽기 수준 캐시에 대조하고, 다른 판본 후보 및 도서관별 상태를 `reading-level-review.json`에 보존한다. 기존 신규 도서 배치 3,146종으로 오프라인 재생했으며, 정확한 캐시 Lexile 2종을 재사용했다. 공식·동일 본문 증거가 없는 다른 판본에서 점수를 승계하지 않았다. 월간 작업은 검증 뒤 기존 절차로 브랜치와 검토용 초안 PR을 시도한다. 마지막 월간 실행에서 저장소가 Actions 토큰의 PR 생성을 거부했다. 이 작업은 보안 설정과 자동 병합 정책을 변경하지 않는다. [기존 월간 실행](https://github.com/gengar200005/Yongsan-Books/actions/runs/46828661764)

외부 점수 조회와 모델 호출은 각 0건으로 추가 서비스 비용은 월 0원이다. 현재 소스별 공개·저장·학습 허가가 확보된 점수 서비스가 없어 실시간 조회, 미확인 도서의 재조회 및 모델 자동화는 연결하지 않았다. 동일 제목·저자의 다른 판본과 새 시리즈를 격리한 모델 검증은 허용된 학습 데이터와 실제 입력 피처가 생긴 뒤 적용할 수 있다. 공식 점수가 부족한 Lexile은 별도 모델을 만들지 않았다. 추정 방식별 결과 개선 및 비용 효과도 미측정이다.

### 재현

공개 원본 `books.json`과 [구립 보관 ZIP](https://github.com/gengar200005/Yongsan-Books/releases/tag/dongbingo-source-46788682976-1)을 내려받은 뒤 기준 커밋의 장서에서 아래 명령을 실행한다. 구립 ZIP의 SHA-256은 자동 대조하며, 이전 앱 장서 SHA-256은 결과 JSON에 기록한다.

```sh
python automation/reading_level_audit.py --historical /path/to/v1-books.json --municipal-zip /path/to/municipal-source.zip --output /tmp/reading-level-audit.json
python automation/verify_repository.py
python -m unittest discover -s automation/tests -v
```
