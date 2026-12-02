// Coverage dates refer to saved holdings. Loan responses are displayed separately.
const CATALOG = {
  release: '2026-12-02-ar-evidence',
  checked: '2026-12-02',
  dongbingo: '동빙고 어린이 영어도서관',
  municipalSearch: 'https://www.yslibrary.or.kr/small/menu/10178/program/30075/searchSimple.do',
};

let municipalLinks;

async function openMunicipalDetails(link, isbn) {
  try {
    municipalLinks ??= fetch('./municipal-links.json?v=' + CATALOG.release, {
      signal: AbortSignal.timeout(3500),
    }).then(response => {
      if (!response.ok) throw new Error();
      return response.json();
    });
    const keys = (await municipalLinks)?.[isbn];
    if (!Array.isArray(keys) || keys.length !== 2 || !keys.every(key => /^[0-9]{1,16}$/.test(key))) return;
    const url = new URL('searchDetailView.do', CATALOG.municipalSearch);
    url.search = new URLSearchParams({
      searchType: 'SIMPLE', searchCategory: 'ALL', searchKey: 'TITLE', searchLibraryArr: 'YT',
      recKey: keys[0], bookKey: keys[1], publishFormCode: 'BO',
    });
    link.href = url.href;
    link.textContent = '구립 자료검색에서 이 책 대출 상태 확인 ↗';
  } catch {
    municipalLinks = undefined;
  }
}

function validLoanIsbn(isbn) {
  if (!/^97[89]\d{10}$/.test(isbn)) return false;
  return [...isbn].reduce((sum, digit, i) => sum + Number(digit) * (i % 2 ? 3 : 1), 0) % 10 === 0;
}

function expandArSearch() {
  activeArStatus = activeIL = '전체';
  arMinVal = 0;
  arMaxVal = arLimit;
  document.getElementById('arMin').value = arMinVal;
  document.getElementById('arMax').value = arMaxVal;
  document.getElementById('arDisplay').textContent = '전체';
  for (const chip of document.querySelectorAll('#arStatusBar .chip, #ilBar .chip')) {
    chip.classList.remove('active-gold');
    chip.classList.toggle('active', chip.textContent.startsWith('전체'));
  }
  updatePresetHighlight();
  apply();
}

function catalogLibraries() {
  return [...new Set(BOOKS.flatMap(book => book.lb))].sort((a, b) => a.localeCompare(b, 'ko'));
}

function loanRow(name, label, available) {
  const row = document.createElement('div');
  row.className = 'loan-result ' + (available ? 'available' : '');
  const library = document.createElement('span');
  library.className = 'lib-name';
  library.textContent = name.replace('서울특별시교육청', '');
  const status = document.createElement('span');
  status.className = 'loan-status';
  status.textContent = label;
  row.append(library, status);
  return row;
}

async function checkLoan(isbn) {
  const area = document.getElementById('loanArea');
  area.textContent = '대출 가능 여부 조회 중…';
  const time = document.createElement('p');
  time.className = 'modal-isbn';
  try {
    const response = await fetch(LOAN_WORKER_URL + '?isbn=' + encodeURIComponent(isbn), {
      cache: 'no-store', signal: AbortSignal.timeout(20000),
    });
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (data.error || !Array.isArray(data.results)) throw new Error();
    const results = document.createElement('div');
    results.className = 'loan-results';
    for (const entry of data.results) {
      if (typeof entry.name !== 'string') continue;
      const available = entry.loanAvailable === true;
      const label = available ? '대출 가능' : entry.status === 'unavailable' ? '대출 불가' : '대출 가능 여부 미확인';
      results.append(loanRow(entry.name, label, available));
    }
    if (!results.childElementCount) {
      results.textContent = data.coverageComplete === true ? '응답한 정보나루 기관에 이 ISBN의 소장 기록이 없습니다.' : '정보나루에서 소장을 확인한 기관이 없습니다.';
    }
    if (data.failedCount > 0) {
      const note = document.createElement('p');
      note.textContent = '응답을 확인하지 못한 기관 ' + data.failedCount + '곳';
      results.append(note);
    }
    area.replaceChildren(results);
  } catch {
    const retry = document.createElement('button');
    retry.className = 'modal-loan-btn';
    retry.textContent = '다시 조회';
    retry.onclick = () => checkLoan(isbn);
    area.replaceChildren('정보나루 조회에 실패했습니다. 대출 상태를 확인할 수 없습니다.', retry);
  }
  time.textContent = '조회 시각 ' + new Date().toLocaleString('ko-KR', {
    timeZone: 'Asia/Seoul', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit',
  }) + ' (한국시간)';
  area.append(time);
}


const LEVEL_LABELS = {
  official: '공식 확인',
  reference: '동일 본문 판본 참조',
  model: '모델 추정',
  legacy_estimate: '기존 AI 추정',
  missing: '미확인',
};

function readingLevelKind(book, metric) {
  if (metric === 'ar' && book.arE === true) return 'official';
  const value = metric === 'ar' ? book.ar : book.lx;
  return book[metric + 'Evidence']?.kind || (value > 0 ? 'legacy_estimate' : 'missing');
}

function lexileBadge(book) {
  if (!book.lxLabel) return book.lx > 0 ? '환산 ' + book.lx + 'L' : '';
  const kind = readingLevelKind(book, 'lexile');
  const prefix = { official: '공식', reference: '참조', model: '추정' }[kind];
  return prefix ? prefix + ' ' + book.lxLabel : book.lxLabel;
}

function lexileSortValue(book) {
  return book.lxLabel || book.lx > 0 ? book.lx : -10000;
}

function readingSourceUrl(source) {
  try {
    const url = new URL(source);
    if (url.protocol === 'https:' && !url.username && !url.password) return url.href;
  } catch {
    return null;
  }
  return null;
}

function lexileNumber(label) {
  const parts = /^(?:(BR)([0-9]{1,4})|(?:AD|HL|IG|NC|GN)?(0|[1-9][0-9]{0,3}))L$/.exec(label);
  if (!parts) return null;
  return parts[1] ? -Number(parts[2]) : Number(parts[3]);
}

function readingLevelIsbn(raw) {
  const isbn = String(raw).replace(/[-\s]/g, '').toUpperCase();
  if (validLoanIsbn(isbn)) return isbn;
  if (!/^\d{9}[0-9X]$/.test(isbn)) return null;
  const values = [...isbn].map(c => c === 'X' ? 10 : Number(c));
  if (values.reduce((sum, digit, i) => sum + digit * (10 - i), 0) % 11) return null;
  const prefix = '978' + isbn.slice(0, 9);
  const sum = [...prefix].reduce((total, digit, i) => total + Number(digit) * (i % 2 ? 3 : 1), 0);
  return prefix + ((10 - sum % 10) % 10);
}

function documentedArModel(proof) {
  return readingSourceUrl(proof.validation)
    && typeof proof.method === 'string' && proof.method.trim()
    && Array.isArray(proof.inputs) && proof.inputs.length > 0
    && proof.inputs.every(input => typeof input === 'string' && input.trim());
}

async function loadReadingLevels(books) {
  let levels;
  try {
    const response = await fetch('./reading-levels.json?v=' + CATALOG.release, {
      signal: AbortSignal.timeout(2000),
    });
    if (!response.ok) return;
    levels = await response.json();
  } catch {
    return;
  }
  for (const book of books) {
    const entry = levels?.[readingLevelIsbn(book.isbn)];
    if (!entry) continue;
    if (book.arE !== true) {
      const ar = entry.arEvidence;
      if (ar && ['official', 'reference', 'model'].includes(ar.kind)
          && readingSourceUrl(ar.source) && Number.isFinite(ar.value) && ar.value > 0
          && (ar.kind !== 'model' || documentedArModel(ar))) {
        book.ar = ar.value;
        book.arE = ar.kind === 'official';
        book.arEvidence = ar;
      }
    }
    const lx = entry.lexileEvidence || {
      kind: 'official', value: entry.lexile, source: entry.source, checked: entry.checked, publisher: true,
    };
    const source = readingSourceUrl(lx.source);
    const value = lexileNumber(lx.value);
    if (source && value !== null && ['official', 'reference', 'model'].includes(lx.kind)
        && (lx.kind !== 'model' || !(book.lx > 0))) {
      book.lx = value;
      book.lxLabel = lx.value;
      book.lexileEvidence = { ...lx, source };
    }
  }
}
