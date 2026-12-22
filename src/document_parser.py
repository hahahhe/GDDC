"""
<Rule-based Document Parser>
pipeline
- Original Document
-> Read Document (텍스트 이외 형식 유지)
-> Extract Metadata (제목, 개정일, 소관 부처, sha256)
-> Detect Structural Boundaries (장, 조, 부칙, 별표 식별 - 정규표현식)
-> SourceUnit (SourceID, Metadata, Offset, Text)
-> Validate (원문 일치, ID 중복, 범위)
=> SourceUnit, Annotated Document
"""

import hashlib
import re
from datetime import date
from pathlib import Path

from .models import Document, SourceLocation, SourceMetadata, SourceUnit

CHAPTER = re.compile(r'^\s*제(\d+)장[ \t]+([^\r\n]+)$')
ARTICLE = re.compile(r'^\s*제(\d+)조(?:의(\d+))?[ \t]*\(([^)\r\n]+)\)')
ADDENDUM = re.compile(r'^\s*부[ \t]*칙[ \t]*<\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.\s*>[ \t]*$')
APPENDIX = re.compile(r'^\s*<별표[ \t]*(\d+)>[ \t]*(.*)$')
REVISION = re.compile(r'^\[(?:제정|일부개정)[ \t]+(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.\s*\]', re.M)
ORGANIZATION = re.compile(r'^([^\r\n()]+부)\([^\r\n()]+\)[ \t]*$', re.M)

def parse_document(path: Path, document_id: str):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    revision_dates = [date(*map(int, m.groups())) for m in REVISION.finditer(text)]
    if not revision_dates:
        raise ValueError(f"No revision date found: {path}")
    revision_date = max(revision_dates)
    version_id = f"{document_id}_{revision_date:%Y%m%d}"
    title = next(line.strip("\ufeff \t") for line in text.splitlines() if line.strip("\ufeff \t"))
    org = ORGANIZATION.search(text.replace("\r\n", '\n').split('제1장', 1)[0])
    doc = Document(document_id=document_id, version_id=version_id,
                   title=title, revision_date=revision_date,
                   organization=org.group(1).strip() if org else None,
                   file_path=path.as_posix(), sha256=hashlib.sha256(raw).hexdigest())

    units: list[SourceUnit] = []
    warnings: list[str] = []
    chapter = None
    chapter_title = None
    addendum_date = None
    section = "main"
    active = None

    # Use the original line endings to advance offsets.
    lines = text.splitlines(keepends=True)
    offsets = []
    cursor = 0
    for line in lines:
        offsets.append(cursor)
        cursor += len(line)

    # Corpus-specific layout correction: the 2026 TXT places the caption
    # of appendix 2 AFTER its table. Never move or rewrite the original text.
    table_starts = {}
    for i, line in enumerate(lines):
        match = APPENDIX.fullmatch(line.rstrip('\r\n'))
        if match and match.group(1) == '2' and '핵심 안전 수칙' in match.group(2):
            candidates = [j for j in range(i) if lines[j].strip() == '재해유형'
                          and j + 1 < i and lines[j+1].strip() == '핵심 안전 수칙']
            if len(candidates) == 1 and not any(APPENDIX.fullmatch(l.rstrip('\r\n')) for l in lines[candidates[0]:i]):
                table_starts[candidates[0]] = (i, match.group(2).strip())
    trailing_captions = {i for i, _ in table_starts.values()}

    def close(end):
        nonlocal active
        if active is None:
            return
        start, suffix, meta = active
        # Trim only trailing whitespace; the gaps remain in the original.
        end = start + len(text[start:end].rstrip())
        units.append(SourceUnit(source_id=f'{version_id}:{suffix}',
                     version_id=version_id, metadata=meta,
                     location=SourceLocation(start_offset=start, end_offset=end),
                     text=text[start:end]))
        active = None

    for i, line in enumerate(lines):
        start = offsets[i]
        content = line.rstrip('\r\n')
        if i in table_starts:
            close(start)
            section = 'appendix'
            _, appendix_title = table_starts[i]
            active = (start, 'appendix:2', SourceMetadata(section_type='appendix', appendix_number=2, appendix_title=appendix_title))
            warnings.append('Appendix 2: trailing caption detected; table start inferred from 재해유형 / 핵심 안전 수칙 headers. Check against original PDF if available.')
            continue
        if i in trailing_captions:
            continue  # Caption belongs to active appendix 2.

        if m := APPENDIX.fullmatch(content):
            close(start)
            section = 'appendix'
            number = int(m.group(1))
            active = (start, f'appendix:{number}', SourceMetadata(section_type='appendix', appendix_number=number, appendix_title=m.group(2).strip()))
        elif m := ADDENDUM.fullmatch(content):
            close(start)
            section = 'addendum'
            addendum_date = date(*map(int, m.groups()))
            chapter = chapter_title = None
        elif section == 'main' and (m := CHAPTER.fullmatch(content)):
            close(start)
            chapter, chapter_title = int(m.group(1)), m.group(2).strip()
        elif section != 'appendix' and (m := ARTICLE.match(content)):
            close(start)
            number, branch, article_title = m.groups()
            article = number + (f'의{branch}' if branch else '')
            key = number + (f'-{branch}' if branch else '')
            suffix = f'main:{key}' if section == 'main' else f'addendum:{addendum_date:%Y%m%d}:{key}'
            active = (start, suffix, SourceMetadata(section_type=section, chapter=chapter, chapter_title=chapter_title,
                      article=article, article_title=article_title, addendum_date=addendum_date))
    close(len(text))

    if not units:
        raise ValueError(f'No source units found: {path}')
    if len({u.source_id for u in units}) != len(units):
        raise ValueError(f'Duplicate Source IDs: {path}')

    # Keep ALL non-source ranges (headings, whitespace, unclassified text).
    # Together with source units they reconstruct the original exactly.
    gaps = []
    cursor = 0
    for unit in units:
        start, end = unit.location.start_offset, unit.location.end_offset
        if start < cursor or text[start:end] != unit.text:
            raise ValueError(f'Invalid source span: {unit.source_id}')
        if start > cursor:
            gaps.append(make_gap(text, cursor, start))
        cursor = end
    if cursor < len(text):
        gaps.append(make_gap(text, cursor, len(text)))
    reconstructed = ''.join(t for _, t in sorted(
        [(u.location.start_offset, u.text) for u in units] + [(g['start_offset'], g['text']) for g in gaps]))
    if reconstructed != text:
        raise ValueError('Source units and gaps do not reconstruct original text')
    return doc, units, gaps, warnings


def make_gap(text, start, end):
    value = text[start:end]
    return {'start_offset': start, 'end_offset': end, 'text': value,
            'kind': 'whitespace' if not value.strip() else 'non_source_text'}


def annotate_document(text: str, units: list[SourceUnit]):
    """For future extraction: insert short source IDs, keep every original character."""
    pieces, mapping = [], {}
    cursor = 0
    for i, unit in enumerate(units, 1):
        start, end = unit.location.start_offset, unit.location.end_offset
        alias = f'S{i:03d}'
        mapping[alias] = unit.source_id
        pieces.extend([text[cursor:start], f'\n[Source ID: {alias}]\n', text[start:end], '\n[/Source]\n'])
        cursor = end
    pieces.append(text[cursor:])
    return ''.join(pieces), mapping