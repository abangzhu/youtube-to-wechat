"""Text helpers for check_evidence: source loading, masking and number parsing.

Everything here is pure: functions return new values and never touch the
article or source files they read.
"""
import html
import json
import re
from pathlib import Path

NON_SOURCE_NAMES = frozenset({
    'article.md', 'transcript.md', 'bilingual-transcript.md', 'title-options.md',
    'self-review.md', 'claims-audit.md', 'evidence.json', 'assets.json',
    'background.md', 'source.json', 'source-checksums.json',
})
SOURCE_SUFFIXES = frozenset({'.txt', '.md', '.json', '.vtt', '.html', '.htm'})
SOURCE_PREFIXES = ('source', 'full_transcript', 'official')
SOURCE_ENDINGS = ('.vtt', '_timestamped.txt', '_parsed.txt', '_cues.json')

TIMESTAMP = re.compile(r'\[?\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?\]?')
ASCII_BOUNDARY = r'(?<![A-Za-z0-9_.])'
DIGITS = r'\d+(?:,\d{3})*(?:\.\d+)?'

SOURCE_NUMBER = re.compile(
    ASCII_BOUNDARY + '(' + DIGITS + r'|\.\d+)\s*(%|％|percent|per cent|thousand|million|billion|trillion|bn|[kKmMbB](?![A-Za-z]))?',
    re.IGNORECASE)
ARTICLE_NUMBER = re.compile(
    ASCII_BOUNDARY + '(' + DIGITS + r')\s*(%|％|百分点|万亿|千万|百万|亿|万|千|million|billion|trillion|[kKmMbB](?![A-Za-z]))?')
SCALE = {
    '%': 1, '％': 1, '百分点': 1, 'percent': 1, 'per cent': 1,
    '万亿': 1e12, '千万': 1e7, '百万': 1e6, '亿': 1e8, '万': 1e4, '千': 1e3,
    'thousand': 1e3, 'million': 1e6, 'billion': 1e9, 'trillion': 1e12,
    'k': 1e3, 'm': 1e6, 'b': 1e9, 'bn': 1e9,
}

MASKS = (
    re.compile(r'^ {0,3}(`{3,}|~{3,}).*?^ {0,3}\1[ \t]*$', re.DOTALL | re.MULTILINE),
    re.compile(r'`[^`\n]+`'),
    re.compile(r'<!--.*?-->', re.DOTALL),
    re.compile(r'!\[[^\]\n]*\]\([^)\n]*\)'),
    re.compile(r'(?<=\])\([^)\n]*\)'),
    re.compile(r'https?://\S+'),
    re.compile(r'^\s*内容来源.*$', re.MULTILINE),
    re.compile(r'^\s*\d+[.)、]\s', re.MULTILINE),
    re.compile(r'\d{4}-\d{2}-\d{2}'),
    re.compile(r'\d{1,2}:\d{2}(?::\d{2})?'),
)
DATE_UNIT_AFTER = re.compile(r'\s*(?:[年月日号]|(?:分钟|分|秒)(?:处|起))')
STRUCTURE_UNIT_AFTER = re.compile(r'\s*(?:章|节|页|部分|条|期|讲|课|篇|卷|届|季|版)')
QUOTATION = re.compile(r'「([^」\n]*)」|『([^』\n]*)』|“([^”\n]*)”|"([^"\n]*)"')
ENTITY = re.compile(
    r'(?<![A-Za-z0-9_])[A-Za-z][A-Za-z0-9]*(?:[.\-+#_][A-Za-z0-9]+)*(?: \d+(?:\.\d+)*(?![\d%]))?')

ONES = {w: i for i, w in enumerate(
    'zero one two three four five six seven eight nine ten eleven twelve thirteen '
    'fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {w: (i + 2) * 10 for i, w in enumerate(
    'twenty thirty forty fifty sixty seventy eighty ninety'.split())}
BIG = {'thousand': 1e3, 'million': 1e6, 'billion': 1e9, 'trillion': 1e12}
DIGIT_WORDS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine'.split())}


def key(value):
    """Stable comparison key for float values parsed from different notations."""
    return float('%.9g' % value)


def squash(text):
    """Lowercase and keep only alphanumerics and CJK, for loose containment."""
    return re.sub(r'[^0-9a-z一-鿿]+', '', text.lower())


def blank(match):
    return re.sub(r'[^\n]', ' ', match.group(0))


def mask_article(text):
    """Blank out code, links, URLs, source line, list numbers and times; keep length and lines."""
    result = text
    for pattern in MASKS:
        result = pattern.sub(blank, result)
    return result


def _string_leaves(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for child in node.values():
            yield from _string_leaves(child)
    elif isinstance(node, list):
        for child in node:
            yield from _string_leaves(child)


def _clean_vtt(raw):
    kept = [line for line in raw.splitlines() if '-->' not in line and not line.startswith('WEBVTT')]
    return re.sub(r'<[^>]+>', '', '\n'.join(kept))


def _clean_html(raw):
    raw = re.sub(r'<(script|style)\b.*?</\1>', ' ', raw, flags=re.DOTALL | re.IGNORECASE)
    return html.unescape(re.sub(r'<[^>]+>', ' ', raw))


def load_source_text(path):
    """Plain text of a source file; JSON contributes string values only, never numeric offsets."""
    raw = Path(path).read_text(encoding='utf-8-sig', errors='replace')
    suffix = Path(path).suffix.lower()
    if suffix == '.json':
        try:
            raw = '\n'.join(_string_leaves(json.loads(raw)))
        except ValueError:
            pass
    elif suffix == '.vtt':
        raw = _clean_vtt(raw)
    elif suffix in ('.html', '.htm'):
        raw = _clean_html(raw)
    return TIMESTAMP.sub(' ', raw)


def discover_sources(task_dir):
    """Original-material files in a task directory; working notes and metadata are excluded."""
    names = sorted(p for p in Path(task_dir).iterdir() if p.is_file())
    return [
        p for p in names
        if p.name not in NON_SOURCE_NAMES
        and p.suffix.lower() in SOURCE_SUFFIXES
        and (p.name.startswith(SOURCE_PREFIXES) or p.name.endswith(SOURCE_ENDINGS))
    ]


def _is_number_word(word):
    return word in ONES or word in TENS or word in BIG or word == 'hundred'


def _parse_spelled(tokens, start):
    total = current = 0
    index, seen = start, False
    while index < len(tokens):
        word = tokens[index]
        if word in ONES or word in TENS:
            current += ONES.get(word, TENS.get(word))
        elif seen and word == 'hundred':
            current = (current or 1) * 100
        elif seen and word in BIG:
            total, current = total + (current or 1) * BIG[word], 0
        elif seen and word == 'and' and index + 1 < len(tokens) and _is_number_word(tokens[index + 1]):
            pass
        else:
            break
        seen, index = True, index + 1
    if not seen:
        return None
    value = float(total + current)
    if index < len(tokens) and tokens[index] == 'point':
        end = index + 1
        while end < len(tokens) and tokens[end] in DIGIT_WORDS:
            end += 1
        if end > index + 1:
            fraction = ''.join(str(DIGIT_WORDS[t]) for t in tokens[index + 1:end])
            value, index = float(f'{int(value)}.{fraction}'), end
    return value, index


def spelled_values(text):
    """Numbers written as English words, e.g. 'ninety four point eight' -> 94.8."""
    tokens = re.findall(r'[a-z]+|[^a-z\s-]', text.lower())
    values, index = set(), 0
    while index < len(tokens):
        parsed = _parse_spelled(tokens, index)
        if parsed is None:
            if tokens[index] == 'half':
                values.add(0.5)
            index += 1
        else:
            values.add(parsed[0])
            index = parsed[1]
    return values


def source_values(text):
    """Every numeric value a source plausibly states: digits (also scaled) and spelled words."""
    values = set(spelled_values(text))
    for match in SOURCE_NUMBER.finditer(text):
        base = float(match[1].replace(',', ''))
        values.add(base)
        unit = (match[2] or '').lower()
        if unit in SCALE:
            values.add(base * SCALE[unit])
    return {key(v) for v in values}


def numeric_values(text):
    """All numbers in a short string (a ledger value), with Chinese/English scale units applied."""
    return {
        key(float(m[1].replace(',', '')) * SCALE.get((m[2] or '').lower(), 1))
        for m in ARTICLE_NUMBER.finditer(text)
    }


def _ascii_letter(char):
    return bool(re.fullmatch(r'[A-Za-z]', char))


def _skippable(text, match, value):
    start = match.start(1)
    before = text[max(0, start - 2):start]
    # Version-like tokens (GPT-5.6, v2) are entities, not quantities; CJK letters do not count.
    if _ascii_letter(before[-1:]) or (before[-1:] == '-' and _ascii_letter(before[:1])):
        return True
    # "Opus 5.5", "GLM 5.3": a plain number after a Latin word is a version; entity check covers it.
    if match[2] is None and before[-1:] == ' ' and _ascii_letter(before[:1]):
        return True
    after_ordinal = text[max(0, start - 3):start].strip().endswith('第')
    if after_ordinal and STRUCTURE_UNIT_AFTER.match(text, match.end(1)):
        return True  # 第 12 章 is a position in the text; 第 12 分钟 or 第 37 次 is a quantity
    if DATE_UNIT_AFTER.match(text, match.end(1)):
        return True
    plain = match[2] is None and '.' not in match[1]
    return plain and (value <= 10 or 1990 <= value <= 2035)


def article_numbers(masked):
    """Checkable numbers in masked article text as (key, raw, line) tuples."""
    found = []
    for match in ARTICLE_NUMBER.finditer(masked):
        value = float(match[1].replace(',', ''))
        if _skippable(masked, match, value):
            continue
        scaled = value * SCALE.get((match[2] or '').lower(), 1)
        found.append((key(scaled), match[0].strip(), masked.count('\n', 0, match.start()) + 1))
    return found


def article_quotes(masked, minimum):
    """Direct quotations long enough to be claims, as (text, line)."""
    found = []
    for match in QUOTATION.finditer(masked):
        text = next(group for group in match.groups() if group is not None)
        if len(squash(text)) >= minimum:
            found.append((text, masked.count('\n', 0, match.start()) + 1))
    return found


def article_entities(masked):
    """Latin-script names/terms (capitalised or containing digits) as (token, line), deduplicated."""
    seen, found = set(), []
    for match in ENTITY.finditer(masked):
        token = match[0]
        has_signal = any(c.isupper() for c in token) or any(c.isdigit() for c in token)
        if len(token) < 3 or not has_signal or squash(token) in seen:
            continue
        seen.add(squash(token))
        found.append((token, masked.count('\n', 0, match.start()) + 1))
    return found
