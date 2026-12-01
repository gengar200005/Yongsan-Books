import collections
import difflib
import re
import unicodedata

DASHES = re.escape("-‐‑‒–—―−")
SPACE = re.compile(r"\s+")
ISBN_LABEL = re.compile(r"(?i)\bISBN(?:-?1[03])?\s*[:：]?\s*")
ISBN_TOKEN = re.compile(r"(?<![0-9A-Z])(?:97[89](?:[\s" + DASHES + r"]*[0-9]){10}|[0-9](?:[\s" + DASHES + r"]*[0-9]){8}[\s" + DASHES + r"]*[0-9X])(?![0-9A-Z])", re.I)
SET_WORD = re.compile(r"(?i)\b(?:boxed\s+set|box\s+set|collection\s+set|complete\s+set|mixed\s+pack|set\s+of\s+\d+)\b|세트|전\s*\d+\s*권")
VOLUME_WORD = re.compile(r"(?i)\b(?:vol(?:ume)?|book|part|no)\.?\s*[0-9]+\b|제\s*\d+\s*권")
NONBOOK_WORD = re.compile(r"(?i)^(?:DVD|CD|VCD|오디오북|전자책|비도서|보드게임|비디오|녹음자료)(?:\b|$)")
TITLE_BRACKET = re.compile(r"[(\[]\s*(the|an|a)\s*[)\]]", re.I)
FORMAT_BRACKET = re.compile(r"\((?:hardcover|paperback|board book|하드커버|페이퍼백)\)", re.I)
TOKEN = re.compile(r"[^\W_]+", re.UNICODE)


def clean(value):
    return SPACE.sub(" ", unicodedata.normalize("NFKC", str(value or ""))).strip()


def canonical_isbn(value):
    digits = re.sub(r"[\s" + DASHES + "]", "", clean(value)).upper()
    if re.fullmatch(r"[0-9]{9}[0-9X]", digits):
        values = [int(char) if char != "X" else 10 for char in digits]
        if sum(val * weight for val, weight in zip(values, range(10, 0, -1))) % 11:
            return None
        stem = "978" + digits[:9]
        return stem + str((-sum(int(char) * weight for char, weight in zip(stem, (1, 3) * 6))) % 10)
    if not re.fullmatch(r"97[89][0-9]{10}", digits):
        return None
    valid = sum(int(char) * weight for char, weight in zip(digits, (1, 3) * 6 + (1,))) % 10 == 0
    return digits if valid else None


def isbn_components(value):
    normalized = ISBN_LABEL.sub("", clean(value))
    direct = canonical_isbn(normalized)
    if direct:
        return (direct,), ()
    good = set()
    bad = []
    for token in ISBN_TOKEN.findall(normalized):
        isbn = canonical_isbn(token)
        if isbn:
            good.add(isbn)
        else:
            bad.append(token)
    if normalized and not good and not bad:
        bad.append(normalized)
    return tuple(sorted(good)), tuple(bad)


def title_keywords(value):
    normalized = TITLE_BRACKET.sub(r"\1 ", clean(value))
    normalized = FORMAT_BRACKET.sub(" ", normalized).casefold().replace("&", " and ")
    normalized = normalized.replace("'", "").replace("’", "")
    return [token for token in TOKEN.findall(normalized) if token not in {"a", "an", "the"}]


def compatible_titles(first, second):
    first_words = title_keywords(first)
    second_words = title_keywords(second)
    if not first_words or not second_words:
        return False
    compact_first = "".join(first_words)
    compact_second = "".join(second_words)
    if compact_first == compact_second:
        return True
    if min(len(compact_first), len(compact_second)) >= 8:
        if compact_first in compact_second or compact_second in compact_first:
            return True
        if difflib.SequenceMatcher(None, compact_first, compact_second).ratio() >= 0.88:
            return True
    first_core, second_core = set(first_words), set(second_words)
    return len(first_core & second_core) / min(len(first_core), len(second_core)) >= 0.8


def compatible_authors(first, second):
    generic = {"author", "written", "illustrated", "edited", "translated", "text", "pictures",
               "words", "story", "with", "and", "from", "by", "editor", "글", "그림", "지음", "옮김"}
    first_names, second_names = (set(title_keywords(value)) - generic for value in (first, second))
    common = {name for name in first_names & second_names if len(name) >= 2}
    return len(common) >= 2 and any(len(name) >= 4 for name in common)


def parse_editions(books):
    legacy = collections.defaultdict(list)
    for row in books:
        isbn = canonical_isbn(row.get("isbn"))
        if isbn:
            legacy[isbn].append(row)
    return legacy
