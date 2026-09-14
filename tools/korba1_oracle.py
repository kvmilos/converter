"""Derive the KorBa 1 -> KorBa 2.0 retagging of the `p1`/`p2` plural genders.

MPDT_1 is tagged with KorBa 1, which marks plural agreement with the two
"przymnogi" genders `p1` (masculine personal) and `p2` (everything else).
MPDT_2000 is the same material retagged with KorBa 2.0, which dropped those
values in favour of an ordinary gender plus an explicit `pt` (plurale tantum)
subgender. Because MPDT_1 is a proper subset of MPDT_2000, the newer corpus is
an exact oracle for what each `p1`/`p2` token should have become.

This script aligns the two by sentence text and prints the observed mapping, so
the rule the converter applies to MPDT_3 (which has no such oracle) can be
derived from evidence rather than guessed.
"""
from __future__ import annotations

import collections
import sys
from collections.abc import Iterator

Sentence = list[list[str]]


def read_sentences(path: str) -> Iterator[Sentence]:
    """Yields each sentence of a CoNLL file as a list of tab-split token rows."""
    block: Sentence = []
    with open(path, encoding='utf-8') as handle:
        for line in handle:
            line = line.rstrip('\n').rstrip('\r')
            if not line.strip():
                if block:
                    yield block
                    block = []
                continue
            if line.startswith('#'):
                continue
            block.append(line.split('\t'))
    if block:
        yield block


def text_of(sentence: Sentence) -> str:
    """Returns the concatenated word forms, used as the alignment key."""
    return ' '.join(row[1] for row in sentence)


def gender_of(tag: str) -> str | None:
    """Returns the `p1`/`p2` value of a positional tag, or None."""
    for part in tag.split(':'):
        if part in ('p1', 'p2'):
            return part
    return None


def main() -> int:
    """
    Compares the two KorBa releases and reports what became of each gender.

    :return: The process exit status
    :rtype: int
    """
    old_path, new_path = sys.argv[1], sys.argv[2]
    new_index: dict[str, list[Sentence]] = collections.defaultdict(list)
    for sentence in read_sentences(new_path):
        new_index[text_of(sentence)].append(sentence)

    observed: collections.Counter[tuple[str, str, str]] = collections.Counter()
    examples: dict[tuple[str, str, str], str] = {}
    unmatched = 0
    matched = 0

    for sentence in read_sentences(old_path):
        candidates = new_index.get(text_of(sentence))
        if not candidates or len(candidates[0]) != len(sentence):
            if any(gender_of(row[4]) for row in sentence):
                unmatched += 1
            continue
        matched += 1
        for old_row, new_row in zip(sentence, candidates[0], strict=True):
            gender = gender_of(old_row[4])
            if not gender or old_row[1] != new_row[1]:
                continue
            key = (old_row[3], gender, new_row[4])
            observed[key] += 1
            examples.setdefault(key, f'{old_row[1]} ({old_row[2]})')

    print(f'aligned sentences: {matched}; sentences with p1/p2 unmatched: {unmatched}\n')
    for (flexeme, gender, new_tag), count in sorted(
        observed.items(), key=lambda kv: (-kv[1], kv[0])
    ):
        print(f'{count:4d}  {flexeme:9s} {gender}  ->  {new_tag:44s} e.g. {examples[(flexeme, gender, new_tag)]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
