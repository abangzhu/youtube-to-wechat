#!/usr/bin/env python3
"""Read-only traceability check: can the article's numbers, quotations and names be found?

For every checkable number, direct quotation and Latin-script name in article.md the
checker looks for support in (a) the original source files of the task directory and
(b) the evidence ledger evidence.json. It reports what has NO support. It cannot tell
whether supported content is understood, attributed or reasoned correctly; that needs
the independent claims audit (references/claims-audit.md).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_text as et  # noqa: E402

CLAIM_TYPES = frozenset({'number', 'entity', 'quote'})
BASES = frozenset({'spoken', 'slide', 'document', 'derived', 'external', 'illustrative'})
OBSERVED_BASES = frozenset({'spoken', 'slide', 'document'})
SUMMARY = '仅检查可追溯性：数字、引语、专名能否在来源或账本中找到；不证明含义、归属和因果正确，仍需独立核验。'


def finding(severity, code, line, message):
    return {'severity': severity, 'code': code, 'line': line, 'message': message}


def _severity(stage):
    return 'warning' if stage == 'draft' else 'error'


def _within(task_dir, relative):
    """Resolved path for an evidence file, or None if it escapes the task directory."""
    root = Path(task_dir).resolve()
    target = (root / relative).resolve()
    return target if target == root or root in target.parents else None


def load_ledger(path, severity):
    """Return (claims, findings). A missing ledger is empty; a broken one is reported."""
    path = Path(path)
    if not path.is_file():
        return [], []
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        claims = data['claims']
        if not isinstance(claims, list) or not all(isinstance(c, dict) for c in claims):
            raise ValueError('claims must be a list of objects')
    except (ValueError, KeyError, TypeError) as exc:
        return [], [finding(severity, 'ledger_invalid', 0, f'evidence.json 无法解析：{exc}')]
    return claims, []


def _claim_text(claim):
    return str(claim.get('zh') or claim.get('text') or '')


def _structure_problems(claim, ids):
    """Schema-level problems for one ledger claim, independent of source content."""
    label = claim.get('id', '?')
    problems = []
    if claim.get('type') not in CLAIM_TYPES:
        problems.append(f'{label}: type 须为 number/entity/quote')
    if claim.get('basis') not in BASES:
        problems.append(f'{label}: basis 须为 spoken/slide/document/derived/external/illustrative')
    if not _claim_text(claim):
        problems.append(f'{label}: 缺少 text')
    basis = claim.get('basis')
    if basis in OBSERVED_BASES and not claim.get('locator'):
        problems.append(f'{label}: {basis} 证据需要 locator（时间戳/页码/章节）')
    if basis == 'external' and not claim.get('source_ref'):
        problems.append(f'{label}: external 证据需要 source_ref')
    if basis == 'derived':
        parents = claim.get('derived_from') or []
        if claim.get('type') != 'number' or not parents or not str(claim.get('formula', '')).strip():
            problems.append(f'{label}: derived 仅用于数字，且需 derived_from 与 formula')
        elif any(p not in ids for p in parents):
            problems.append(f'{label}: derived_from 引用了不存在的 id')
    conflict = claim.get('conflict')
    if conflict is not None and not (isinstance(conflict, dict) and str(conflict.get('resolution', '')).strip()):
        problems.append(f'{label}: conflict 必须写明 resolution（采用哪个值及依据）')
    if claim.get('type') == 'quote' and claim.get('basis') in ('spoken', 'document') and not claim.get('source_text'):
        problems.append(f'{label}: 引语需要 source_text（来源原文）')
    return problems


def _content_problems(claim, source_blob, source_vals, task_dir):
    """Problems that need the actual source or evidence file."""
    label, basis = claim.get('id', '?'), claim.get('basis')
    if basis == 'slide':
        target = _within(task_dir, claim['evidence_file']) if claim.get('evidence_file') else None
        if target is None or not target.is_file():
            return 'ledger_missing_file', f'{label}: slide 证据需要任务目录内真实存在的 evidence_file'
    if basis not in ('spoken', 'document'):
        return None
    if claim.get('type') == 'number' and not et.numeric_values(_claim_text(claim)) <= source_vals:
        return 'ledger_unverified', f'{label}: 账本称来自来源，但来源里找不到数值 {_claim_text(claim)}'
    if claim.get('type') == 'entity' and et.squash(_claim_text(claim)) not in source_blob:
        return 'ledger_unverified', f'{label}: 来源里找不到专名 {_claim_text(claim)}'
    original = et.squash(str(claim.get('source_text', '')))
    if claim.get('type') == 'quote' and (not original or original not in source_blob):
        return 'ledger_unverified', f'{label}: source_text 在来源中找不到'
    return None


def validate_ledger(claims, source_blob, source_vals, task_dir, severity):
    """Return (valid_claims, findings)."""
    ids = [c.get('id') for c in claims]
    ids_seen = set(ids)
    valid, findings = [], []
    for index, claim in enumerate(claims):
        problems = _structure_problems(claim, ids_seen)
        if ids.count(claim.get('id')) > 1 or not claim.get('id'):
            problems.append(f"第 {index + 1} 条: id 缺失或重复")
        if problems:
            findings.extend(finding(severity, 'ledger_invalid', 0, p) for p in problems)
            continue
        content = _content_problems(claim, source_blob, source_vals, task_dir)
        if content:
            findings.append(finding(severity, content[0], 0, content[1]))
        else:
            valid.append(claim)
    return valid, findings


def _article_findings(masked, source_blob, source_vals, valid, min_quote, severity):
    ledger_numbers = {v for c in valid if c['type'] == 'number' for v in et.numeric_values(_claim_text(c))}
    ledger_quotes = [et.squash(_claim_text(c)) for c in valid if c['type'] == 'quote']
    ledger_entities = [et.squash(_claim_text(c)) for c in valid if c['type'] == 'entity']
    findings = [
        finding(severity, 'orphan_number', line, f'数字“{raw}”在来源和账本中均无出处；补账本或核对来源。')
        for value, raw, line in et.article_numbers(masked)
        if value not in source_vals and value not in ledger_numbers
    ]
    for text, line in et.article_quotes(masked, min_quote):
        wanted = et.squash(text)
        if wanted not in source_blob and not any(wanted in q for q in ledger_quotes):
            findings.append(finding(severity, 'unbacked_quote', line, f'直接引语“{text[:24]}”无来源原文或账本登记。'))
    for token, line in et.article_entities(masked):
        wanted = et.squash(token)
        if wanted not in source_blob and not any(wanted in e for e in ledger_entities):
            findings.append(finding('warning', 'orphan_entity', line, f'专名“{token}”不在来源中；若为编辑补充，登记为 external 并写明 source_ref。'))
    return findings


def check_evidence(article, task_dir=None, ledger=None, sources=None, also=(), stage='draft', min_quote=8):
    """Return finding records; never writes to any file."""
    if stage not in {'draft', 'awaiting-title', 'ready'}:
        raise ValueError('Unknown delivery stage')
    article = Path(article)
    task_dir = Path(task_dir) if task_dir else article.parent
    severity = _severity(stage)
    paths = [Path(p) for p in sources] if sources is not None else et.discover_sources(task_dir)
    paths = paths + [Path(p) for p in also]
    if not paths:
        return [finding(severity, 'no_source_text', 0, '未找到原始来源文本（source*、full_transcript*、*.vtt 等）；无法核对可追溯性。')]
    source_text = '\n'.join(et.load_source_text(p) for p in paths)
    source_blob, source_vals = et.squash(source_text), et.source_values(source_text)
    claims, findings = load_ledger(ledger or task_dir / 'evidence.json', severity)
    valid, ledger_findings = validate_ledger(claims, source_blob, source_vals, task_dir, severity)
    masked = et.mask_article(article.read_text(encoding='utf-8-sig'))
    body = _article_findings(masked, source_blob, source_vals, valid, min_quote, severity)
    return findings + ledger_findings + body


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('article', type=Path)
    parser.add_argument('--stage', choices=['draft', 'awaiting-title', 'ready'], default='draft')
    parser.add_argument('--task-dir', type=Path, help='默认为 article.md 所在目录')
    parser.add_argument('--ledger', type=Path, help='默认为任务目录下 evidence.json')
    parser.add_argument('--source', type=Path, action='append', help='显式指定来源文件（可重复），覆盖自动发现')
    parser.add_argument('--also', type=Path, action='append', default=[], help='额外当作来源的文件，如旧任务的 transcript.md')
    parser.add_argument('--format', choices=['text', 'json'], default='text')
    args = parser.parse_args(argv)
    try:
        findings = check_evidence(args.article, args.task_dir, args.ledger, args.source, args.also, args.stage)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    errors = sum(f['severity'] == 'error' for f in findings)
    warnings = sum(f['severity'] == 'warning' for f in findings)
    if args.format == 'json':
        print(json.dumps({'stage': args.stage, 'errors': errors, 'warnings': warnings, 'findings': findings}, ensure_ascii=False, indent=2))
    else:
        for f in findings:
            print(f"{f['severity']} {args.article}:{f['line']} [{f['code']}] {f['message']}")
        print(f'{errors} error(s), {warnings} warning(s)。{SUMMARY}')
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
