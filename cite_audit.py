#!/usr/bin/env python3
"""cite-audit: check that a manuscript's citations and its reference list agree.

Every paper gets the same three mistakes eventually: a citation whose reference
entry is missing, a reference nobody cited, and a year that changed in one place
and not the other. This tool finds those three. It does not check that a source
exists, that it says what the sentence claims, or that the reference is formatted
in any particular style. Those are different problems, and pretending to solve
them is how tools end up trusted for something they cannot do.

Two styles are understood: author-year, as in (Smith et al., 2023) or
(Smith & Jones 2021), and numeric, as in [3] or [3, 7-9].
"""

import argparse
import re
import sys

# (Smith et al., 2023)  (Smith and Jones 2021)  (van der Berg, 2019a)
AUTHOR_YEAR = re.compile(
    r'\((?P<body>[^()]*?)(?P<year>(?:19|20)\d{2})[a-z]?\)')
# a single citation inside a bracket: "Smith et al., 2023"
SINGLE = re.compile(
    r'(?P<surname>[A-Z][A-Za-z\u00C0-\u024F\'\-]+)'
    r'(?:\s+et\s+al\.?|\s*(?:&|and)\s*[A-Z][A-Za-z\u00C0-\u024F\'\-]+)?'
    r'\s*,?\s*(?P<year>(?:19|20)\d{2})[a-z]?')
# [3]  [3, 7-9]  [3–9]
NUMERIC = re.compile(r'\[(?P<body>\d+(?:\s*[-\u2013]\s*\d+)?(?:\s*[,;]\s*\d+(?:\s*[-\u2013]\s*\d+)?)*)\]')
# a numbered reference entry: "1. Smith, J. (2023). Title..."
NUMBERED_ENTRY = re.compile(r'^\s*(?P<number>\d{1,3})[.)]\s+(?P<body>.+)$')
YEAR_IN_TEXT = re.compile(r'\b(?P<year>(?:19|20)\d{2})[a-z]?\b')
LEADING_SURNAME = re.compile(r'^(?P<surname>[A-Z][A-Za-z\u00C0-\u024F\'\-]+)')


def expand_numbers(body):
    """'3, 7-9' -> [3, 7, 8, 9]"""
    out = []
    for chunk in re.split(r'\s*[,;]\s*', body.strip()):
        if not chunk:
            continue
        if re.search(r'[-\u2013]', chunk):
            low, high = re.split(r'\s*[-\u2013]\s*', chunk, maxsplit=1)
            try:
                out.extend(range(int(low), int(high) + 1))
            except ValueError:
                continue
        else:
            try:
                out.append(int(chunk))
            except ValueError:
                continue
    return out


def author_year_citations(text):
    """[(surname, year)] for every author-year citation in the text, in order."""
    found = []
    for match in AUTHOR_YEAR.finditer(text):
        for citation in SINGLE.finditer(match.group('body') + ' ' + match.group('year')):
            found.append((citation.group('surname'), citation.group('year')))
    return found


def numeric_citations(text):
    """[number] for every numeric citation in the text."""
    found = []
    for match in NUMERIC.finditer(text):
        found.extend(expand_numbers(match.group('body')))
    return found


def reference_entries(text):
    """The reference list as dicts: number (or None), surname (or None), year (or None)."""
    entries = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        number = None
        body = line
        numbered = NUMBERED_ENTRY.match(line)
        if numbered:
            number = int(numbered.group('number'))
            body = numbered.group('body')
        year = YEAR_IN_TEXT.search(body)
        surname = LEADING_SURNAME.match(body)
        entries.append({
            'number': number,
            'surname': surname.group('surname') if surname else None,
            'year': year.group('year') if year else None,
            'text': line[:120],
        })
    return entries


def audit(manuscript, references, style='author-year'):
    """Compare the citations with the reference list.

    Returns a dict of problems. Each list is sorted so the output is stable.
    """
    cited = author_year_citations(manuscript) if style == 'author-year' else numeric_citations(manuscript)
    entries = reference_entries(references)

    if style == 'numeric':
        listed = {entry['number'] for entry in entries if entry['number'] is not None}
        missing = sorted({number for number in cited if number not in listed})
        uncited = sorted({number for number in listed if number not in cited})
        return {'missing_entries': missing, 'uncited_entries': uncited, 'year_mismatches': []}

    listed = {(entry['surname'], entry['year']) for entry in entries
              if entry['surname'] and entry['year']}
    surnames_listed = {surname for surname, _ in listed}
    # a surname that is listed with another year is a mismatch, not a missing entry
    missing = sorted({citation for citation in cited
                      if citation not in listed and citation[0] not in surnames_listed})
    uncited = sorted(listed - set(cited))
    # a surname that is listed, but only with a different year
    mismatches = sorted({(surname, year, tuple(sorted({other for other_surname, other in listed
                                                      if other_surname == surname})))
                         for surname, year in cited
                         if (surname, year) not in listed and surname in surnames_listed})
    return {'missing_entries': missing, 'uncited_entries': uncited, 'year_mismatches': mismatches}


def render(result, style):
    lines = []
    if style == 'numeric':
        if result['missing_entries']:
            lines.append('cited but no reference entry: %s'
                         % ', '.join(str(number) for number in result['missing_entries']))
        if result['uncited_entries']:
            lines.append('listed but never cited: %s'
                         % ', '.join(str(number) for number in result['uncited_entries']))
        if not lines:
            lines.append('every citation has an entry, and every entry is cited')
        return '\n'.join(lines)

    if result['missing_entries']:
        lines.append('cited but no reference entry: %s'
                     % '; '.join('%s %s' % pair for pair in result['missing_entries']))
    for surname, year, listed_years in result['year_mismatches']:
        lines.append('year does not match the entry: %s cited as %s, listed as %s'
                     % (surname, year, ', '.join(listed_years)))
    if result['uncited_entries']:
        lines.append('listed but never cited: %s'
                     % '; '.join('%s %s' % pair for pair in result['uncited_entries']))
    if not lines:
        lines.append('every citation has an entry, and every entry is cited')
    return '\n'.join(lines)


def count_problems(result):
    return (len(result['missing_entries']) + len(result['uncited_entries'])
            + len(result['year_mismatches']))


def split_manuscript(text):
    """Split a manuscript into body and reference list at a References heading."""
    match = re.search(r'^#{0,3}\s*(References|Reference list|Bibliography|Literature cited)\s*$',
                      text, re.IGNORECASE | re.MULTILINE)
    if not match:
        return text, ''
    return text[:match.start()], text[match.end():]


def main(argv=None):
    parser = argparse.ArgumentParser(prog='cite-audit', description=__doc__)
    parser.add_argument('--manuscript', required=True,
                        help='file with the manuscript text, or - for stdin')
    parser.add_argument('--references',
                        help='file with only the reference list; omit to use the References section')
    parser.add_argument('--style', default='author-year', choices=('author-year', 'numeric'))
    args = parser.parse_args(argv)

    if args.manuscript == '-':
        text = sys.stdin.read()
    else:
        with open(args.manuscript, encoding='utf-8') as handle:
            text = handle.read()

    body, section = split_manuscript(text)
    if args.references:
        with open(args.references, encoding='utf-8') as handle:
            references = handle.read()
    elif section.strip():
        references = section
    else:
        print('no reference list found: add a "References" heading or pass --references', file=sys.stderr)
        return 2

    result = audit(body, references, style=args.style)
    print(render(result, args.style))
    return 1 if count_problems(result) else 0


if __name__ == '__main__':
    sys.exit(main())
