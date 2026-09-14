"""
Dumps one sentence as it appears in every layer of the pipeline.

An analysis can only be judged against the annotation it starts from, so this
collects, for a single KorBa identifier:

  * the source tree in data/original (as received),
  * the source tree in data/corrected_new (normalised by corrector.py),
  * our conversion in data/ud,
  * the published UD_Polish-MPDT analysis of the same sentence.

Usage:
    python -m tools.show_sentence 'ArnKośnMąd#1.33-s'
"""
import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPORA = ('MPDT_1', 'MPDT_2', 'MPDT_2000', 'MPDT_3_v_0.1')

# The same sentence is identified differently depending on which release it is
# read from: MPDT_2000 and MPDT_3 write 'korba2_manual#ArnKośnMąd#segm_1.33-s'
# where MPDT_1 and MPDT_2 write 'ArnKośnMąd#morph_1.33-s'. Only the document and
# the segment number identify the sentence; the rest names the release and the
# processing step it came through.
RELEASE_PREFIX = re.compile(r'^korba\d*_manual#')
STEP_INFIX = re.compile(r'#(?:segm|morph)_')


def canonical_key(identifier: str | None) -> str:
    """
    Reduces an orig_file_sentence to the part that identifies the sentence.

    :param str identifier: The identifier as written in the file
    :return: The document and segment, e.g. 'ArnKośnMąd#1.33-s'
    :rtype: str
    """
    if not identifier:
        return ''
    return STEP_INFIX.sub('#', RELEASE_PREFIX.sub('', identifier.strip()))


def read_blocks(path: str) -> list[list[str]]:
    """
    Splits a CoNLL/CoNLL-U file into blank-line separated blocks.

    :param str path: Path to the file
    :return: One list of lines per sentence
    :rtype: list[list[str]]
    """
    blocks: list[list[str]] = []
    current: list[str] = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\r\n')
            if not line.strip():
                if current:
                    blocks.append(current)
                    current = []
            else:
                current.append(line)
    if current:
        blocks.append(current)
    return blocks


def source_index(corpus: str, layer: str) -> dict[str, tuple[int, list[str]]]:
    """
    Indexes a source CoNLL file by canonical sentence key.

    The identifier lives in the MISC column of every token as ``SentId=...``.

    :param str corpus: Corpus name, e.g. 'MPDT_2000'
    :param str layer: Directory under data/, e.g. 'original'
    :return: Mapping from canonical key to (1-based position, lines)
    :rtype: dict[str, tuple[int, list[str]]]
    """
    path = os.path.join(ROOT, 'data', layer, f'{corpus}.conll')
    if not os.path.exists(path):
        return {}
    index = {}
    for position, block in enumerate(read_blocks(path), start=1):
        match = re.search(r'SentId=([^\t|]+)', block[0])
        if match:
            index[canonical_key(match.group(1))] = (position, block)
    return index


def ud_index(path: str, key_from: str = 'orig') -> dict[str, list[str]]:
    """
    Indexes a CoNLL-U file by canonical sentence key.

    :param str path: Path to the .conllu file
    :param str key_from: 'orig' to key on the orig_file_sentence comment,
        'text' to key on the sentence text
    :return: Mapping from key to the block of lines
    :rtype: dict[str, list[str]]
    """
    if not os.path.exists(path):
        return {}
    index = {}
    for block in read_blocks(path):
        key = None
        for line in block:
            if key_from == 'orig' and line.startswith('# orig_file_sentence'):
                key = canonical_key(line.split('=', 1)[1].strip())
            elif key_from == 'text' and line.startswith('# text ='):
                key = line.split('=', 1)[1].strip()
        if key:
            index[key] = block
    return index


def show(key: str) -> None:
    """
    Prints every available view of one sentence.

    :param str key: The canonical sentence key
    """
    print('=' * 100)
    print(f'SENTENCE {key}')
    print('=' * 100)

    for corpus in CORPORA:
        for layer in ('original', 'corrected_new'):
            index = source_index(corpus, layer)
            if key not in index:
                continue
            position, block = index[key]
            print(f'\n----- data/{layer}/{corpus}.conll  (sentence #{position}) -----')
            print('ID\tFORM\tLEMMA\tPOS\tTAG\tFEATS\tHEAD\tDEPREL')
            for line in block:
                print('\t'.join(line.split('\t')[:8]))
            break

    text = None
    for corpus in CORPORA:
        path = os.path.join(ROOT, 'data', 'ud', f'{corpus}.conllu')
        ud = ud_index(path)
        if key in ud:
            print(f'\n----- data/ud/{corpus}.conllu (our conversion) -----')
            print('\n'.join(ud[key]))
            for line in ud[key]:
                if line.startswith('# text ='):
                    text = line.split('=', 1)[1].strip()
            break

    # The published release carries no KorBa identifier, so it can only be
    # found by its text. The text is reconstructed identically on both sides,
    # which makes the match exact when it exists at all.
    published = {}
    for path in sorted(glob.glob(os.path.join(ROOT, 'data/external/UD_Polish-MPDT/*.conllu'))):
        published.update(ud_index(path, key_from='text'))
    if text and text in published:
        print('\n----- published UD_Polish-MPDT (same sentence, released analysis) -----')
        print('\n'.join(published[text]))
    elif text:
        print('\n----- published UD_Polish-MPDT: no sentence with this exact text -----')


def main() -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('key', help='canonical sentence key')
    args = parser.parse_args()
    show(args.key)


if __name__ == '__main__':
    main()
