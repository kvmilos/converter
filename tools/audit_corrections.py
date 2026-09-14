"""
Attributes every difference between the received and the corrected source.

`data/corrected_new` is not a damaged copy of `data/original`: each difference
is a deliberate normalisation performed by ``corrector.py``. This script proves
that, by re-deriving the corrected file one rule at a time and recording which
rule accounts for each changed line.

A line that changes but that no rule explains is a bug -- either an
undocumented correction or a rule doing more than it claims.

Usage:
    python -m tools.audit_corrections
    python -m tools.audit_corrections --examples 3
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPORA = ('MPDT_1', 'MPDT_2', 'MPDT_2000', 'MPDT_3_v_0.1')

# Each rule is (name, description, function). The functions mirror the steps of
# corrector.correct_conll_line_fields exactly, in the same order; the audit
# fails loudly if the composition stops matching the real corrector.
RULES = (
    ('feats-colon-to-pipe',
     "FEATS (column 6) separates values with ':' instead of '|'",
     lambda f: f.__setitem__(5, f[5].replace(':', '|')) if ':' in f[5] else None),
    ('maniem1-typo',
     "the gender 'maniem1' is a misspelling of 'manim1'",
     lambda f: f.__setitem__(5, f[5].replace('maniem1', 'manim1')) if 'maniem1' in f[5] else None),
    ('zneut-typo',
     "the accentability value 'zneut' is a misspelling of 'neut'",
     lambda f: [f.__setitem__(4, f[4].replace('zneut', 'neut')),
                f.__setitem__(5, f[5].replace('zneut', 'neut'))]
     if ('zneut' in f[4] or 'zneut' in f[5]) else None),
    ('n2-withdrawn',
     "the gender 'n2' was withdrawn from the tagset and is now plain 'n'",
     lambda f: [f.__setitem__(4, re.sub(r'\bn2\b', 'n', f[4])),
                f.__setitem__(5, re.sub(r'\bn2\b', 'n', f[5]))]),
    ('gender-m-vs-feats-n',
     "the positional tag says masculine where FEATS says neuter; FEATS wins",
     lambda f: f.__setitem__(4, re.sub(r':m(?=:|$)', ':n', f[4]))
     if 'n' in f[5].split('|') else None),
    ('pos-trim',
     "the POS column (4) carries appended features; only the flexeme belongs there",
     lambda f: f.__setitem__(3, f[3].split(':')[0]) if ':' in f[3] else None),
    ('aglt-lemma',
     "the agglutinative clitic can only be a form of 'być'",
     lambda f: f.__setitem__(2, 'być') if f[3].startswith('aglt') and f[2] != 'być' else None),
    ('tag-feats-resync',
     "the positional tag and FEATS disagree on how many values there are",
     None),  # handled specially below: it depends on the other rules having run
)


def apply_rules(line: str) -> tuple[str, list[str]]:
    """
    Corrects one line, recording which rules changed it.

    :param str line: A line of the received source
    :return: The corrected line and the names of the rules that fired
    :rtype: tuple[str, list[str]]
    """
    fields = line.split('\t')
    fired = []

    for name, _, function in RULES[:-1]:
        before = list(fields)
        function(fields)
        if fields != before:
            fired.append(name)

    pos_feats_parts = fields[4].split(':')
    feats_from_pos_feats = pos_feats_parts[1:] if len(pos_feats_parts) > 1 else []
    feats_from_token = [] if fields[5] == '_' else fields[5].split('|')
    if len(feats_from_pos_feats) != len(feats_from_token):
        rebuilt = fields[3] + (':' + ':'.join(feats_from_token) if feats_from_token else '')
        if rebuilt != fields[4]:
            fired.append('tag-feats-resync')
        fields[4] = rebuilt

    return '\t'.join(fields), fired


def audit(corpus: str, examples: int) -> tuple[int, int, dict[str, int], list[str]]:
    """
    Audits one corpus.

    :param str corpus: The corpus name
    :param int examples: How many worked examples to keep per rule
    :return: lines compared, lines changed, per-rule counts, unexplained lines
    :rtype: tuple[int, int, dict[str, int], list[str]]
    """
    received = os.path.join(ROOT, 'data/original', f'{corpus}.conll')
    corrected = os.path.join(ROOT, 'data/corrected_new', f'{corpus}.conll')

    counts: dict[str, int] = {}
    shown: dict[str, int] = {}
    unexplained: list[str] = []
    compared = changed = 0

    with open(received, encoding='utf-8') as a, open(corrected, encoding='utf-8') as b:
        # The two files are the same file before and after correction, so a
        # difference in length is a fault worth raising rather than ignoring.
        for number, (left, right) in enumerate(zip(a, b, strict=True), start=1):
            left, right = left.rstrip('\r\n'), right.rstrip('\r\n')
            if not left.strip():
                continue
            compared += 1
            if left == right:
                continue
            changed += 1

            produced, fired = apply_rules(left)
            if produced.rstrip('\r\n') != right:
                unexplained.append(
                    f'    line {number}: corrector output not reproduced\n'
                    f'      received:  {left}\n'
                    f'      corrected: {right}\n'
                    f'      rederived: {produced}')
                continue
            if not fired:
                unexplained.append(f'    line {number}: changed but no rule fired\n'
                                   f'      received:  {left}\n'
                                   f'      corrected: {right}')
                continue
            for name in fired:
                counts[name] = counts.get(name, 0) + 1
                if shown.get(name, 0) < examples:
                    shown[name] = shown.get(name, 0) + 1
                    print(f'    e.g. [{name}] line {number}')
                    print(f'         -  {left}')
                    print(f'         +  {right}')

    return compared, changed, counts, unexplained


EXPECTED_TOTALS: dict[str, int] = {
    'tag-feats-resync': 468,
    'zneut-typo': 266,
    'pos-trim': 7,
    'aglt-lemma': 2,
    'n2-withdrawn': 1,
    'gender-m-vs-feats-n': 1,
}


def main() -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples', type=int, default=1,
                        help='worked examples to print per rule per corpus')
    parser.add_argument('--check', action='store_true',
                        help='assert that rule counts match locked regression totals')
    args = parser.parse_args()

    descriptions = {name: text for name, text, _ in RULES}
    totals: dict[str, int] = {}
    problems = 0

    for corpus in CORPORA:
        print(f'\n=== {corpus} ===')
        compared, changed, counts, unexplained = audit(corpus, args.examples)
        print(f'  {compared} token lines, {changed} changed')
        for name, count in sorted(counts.items(), key=lambda kv: -kv[1]):
            print(f'    {count:6}  {name:24} {descriptions[name]}')
            totals[name] = totals.get(name, 0) + count
        if unexplained:
            problems += len(unexplained)
            print(f'  *** {len(unexplained)} UNEXPLAINED difference(s) ***')
            for entry in unexplained[:10]:
                print(entry)

    print('\n=== all corpora ===')
    for name, count in sorted(totals.items(), key=lambda kv: -kv[1]):
        print(f'    {count:6}  {name:24} {descriptions[name]}')
    for name, text, _ in RULES:
        if name not in totals:
            print(f'    {"0":>6}  {name:24} {text}   <- rule never fires')

    if problems:
        print(f'\nFAILED: {problems} difference(s) that no rule explains')
        sys.exit(1)
    if args.check:
        assert totals == EXPECTED_TOTALS, f"Totals mismatch: got {totals}, expected {EXPECTED_TOTALS}"
        print('\nRegression check passed: counts match expected totals.')
    print('\nEvery difference between the received and the corrected source is '
          'accounted for by a documented rule.')


if __name__ == '__main__':
    main()
