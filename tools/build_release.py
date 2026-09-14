"""
Builds the three release files of UD_Polish-MPDT from the converter's output.

The published treebank is MPDT_2000 split into train, dev and test. That split
may not be disturbed: UD asks for a split that is stable across releases, so a
sentence that has once been published in `test` stays in `test` for good. This
script therefore takes the membership of every published sentence from the
published files themselves, and only decides where the new material goes.

The new material is MPDT_3, which is disjoint from MPDT_2000. Its sentences are
numbered on from the last published id and are assigned whole documents at a
time, so that no document straddles two files. Enough documents go to `dev` to
keep it at a tenth of what is not `test`, which is what
https://universaldependencies.org/release_checklist.html asks for; the rest go
to `train`.

Run with:

    python -m tools.build_release [--out DIR]

Nothing is written unless every check passes.
"""
import argparse
import os
import shutil
import sys

# Where the conversion leaves its output, and where the published release sits.
PUBLISHED = 'data/external/UD_Polish-MPDT'
CONVERTED_PUBLISHED = 'data/ud/MPDT_2000.conllu'
CONVERTED_NEW = 'data/ud/MPDT_3_v_0.1.conllu'
SPLITS = ('train', 'dev', 'test')

# The documents of MPDT_3 that go to `dev`. They were picked to bring `dev` up
# to a tenth of the non-test material while distributing genres proportionally
# and avoiding test leakage. A document is never split between two files.
DEV_DOCUMENTS = frozenset({
    # bible
    'BW_Prz', 'BG_Mt', 'BW_Syr',
    # legal
    'BlackOstrowPrawo', 'SkrzetPrawo', 'UniwNar', 'KołłątajUstan', 'KonstSejm1642',
    # fiction
    'AwanturyArab', 'KrasicPrzypadki', 'VoltPrzybKandyd',
    # nonfiction
    'BaranNot', 'CzacFSkarga', 'DowNiebo', 'EksSum', 'GalRoz',
    'HarpeWróbHist', 'HofMem', 'JuanLib', 'KhevBrodArsMil',
    'LesLeśFNauka', 'ListRzym',
    'LwowPismoUwiad_1784_39', 'MaucHist', 'OkęcUwagi',
    'RolSzylSpos', 'ScotSekr', 'SkupNow',
    'SmalcBóst', 'TisOnan', 'TurnPogrzeb',
    'WiadCudz_1704_29III', 'WitkJSyn', 'WolanDubinWol',
    'WolsJInstal', 'WłodekNauki',
    'ZbiórWiad_1784_II_6', 'ZwierPrzykład_s',
    'BotŁęczRel_II', 'BohJProg_I_Wstęp', 'BystrzInfPolem', 'BenReg',
})

# What the release has to come to. The published sentences and their words are
# fixed; the new ones are counted here so that a change in the conversion that
# adds or loses a word cannot slip into a release unnoticed. The treebank comes
# to 59,300 words, which puts it in the band where the release checklist asks
# for at least 10,000 words of test and a tenth of the rest as dev: test keeps
# the 10,005 words it was published with, and dev takes a tenth of the 12,027
# new ones.
EXPECTED = {
    'train': (1876, 44346),
    'dev': (216, 4949),
    'test': (423, 10005),
}

# The id of the last published sentence. Everything above it is new.
LAST_PUBLISHED_ID = 2018


class Sentence:
    """One CoNLL-U sentence: its comment lines and its token lines."""

    def __init__(self, comments: list[str], tokens: list[str]) -> None:
        """Holds the lines of one sentence exactly as they were read."""
        self.comments = comments
        self.tokens = tokens

    @property
    def sent_id(self) -> str:
        """The value of the `sent_id` comment."""
        return self.comment('sent_id')

    @property
    def document(self) -> str:
        """
        The name of the source document.

        The tracking comment reads `korba1_manual#DOCNAME#segm_...`, and the
        middle field is the document the sentence was taken from.
        """
        parts = self.comment('orig_file_sentence').split('#')
        return parts[1] if len(parts) > 2 else ''

    @property
    def words(self) -> int:
        """
        The number of syntactic words.

        A multiword token spans words rather than being one, so it is not
        counted; this is the figure the release checklist speaks of.
        """
        return sum(1 for line in self.tokens if line.split('\t', 1)[0].isdigit())

    def comment(self, key: str) -> str:
        """The value of one comment line, or the empty string if there is none."""
        prefix = f'# {key} = '
        for line in self.comments:
            if line.startswith(prefix):
                return line[len(prefix):]
        return ''

    def renumber(self, sent_id: int) -> None:
        """Gives the sentence a new `sent_id`, leaving every other comment alone."""
        self.comments = [
            f'# sent_id = {sent_id}' if line.startswith('# sent_id = ') else line
            for line in self.comments
        ]

    def text(self) -> str:
        """The sentence as it is written in a CoNLL-U file, blank line included."""
        return '\n'.join(self.comments + self.tokens) + '\n\n'


def read_conllu(path: str) -> list[Sentence]:
    """
    Reads a CoNLL-U file into sentences.

    :param str path: The file to read
    :return: Its sentences, in the order they appear
    :rtype: list[Sentence]
    """
    sentences: list[Sentence] = []
    comments: list[str] = []
    tokens: list[str] = []
    with open(path, encoding='utf-8') as handle:
        for line in handle:
            line = line.rstrip('\n')
            if not line:
                if tokens:
                    sentences.append(Sentence(comments, tokens))
                comments, tokens = [], []
            elif line.startswith('#'):
                comments.append(line)
            else:
                tokens.append(line)
    if tokens:
        sentences.append(Sentence(comments, tokens))
    return sentences


def published_membership() -> dict[str, str]:
    """
    Reads which file each published sentence belongs to.

    :return: A mapping from `sent_id` to one of 'train', 'dev', 'test'
    :rtype: dict[str, str]
    """
    membership = {}
    for split in SPLITS:
        path = os.path.join(PUBLISHED, f'pl_mpdt-ud-{split}.conllu')
        previous = 0
        for sentence in read_conllu(path):
            current = int(sentence.sent_id)
            if current <= previous:
                raise ValueError(
                    f'{path} is not in ascending sentence order: {current} follows {previous}')
            previous = current
            membership[sentence.sent_id] = split
    return membership


def build() -> dict[str, list[Sentence]]:
    """
    Assembles the three files.

    :return: The sentences of each file, in the order they are to be written
    :rtype: dict[str, list[Sentence]]
    """
    membership = published_membership()
    buckets: dict[str, list[Sentence]] = {split: [] for split in SPLITS}

    published = read_conllu(CONVERTED_PUBLISHED)
    for sentence in published:
        split = membership.get(sentence.sent_id)
        if split is None:
            raise ValueError(
                f'sentence {sentence.sent_id} is not in the published release; '
                'a sentence may not be added to the published part')
        buckets[split].append(sentence)
    if len(published) != len(membership):
        missing = sorted(set(membership) - {s.sent_id for s in published}, key=int)
        raise ValueError(f'the conversion no longer has published sentences {missing}')

    next_id = LAST_PUBLISHED_ID + 1
    for sentence in read_conllu(CONVERTED_NEW):
        split = 'dev' if sentence.document in DEV_DOCUMENTS else 'train'
        sentence.renumber(next_id)
        next_id += 1
        buckets[split].append(sentence)

    for split in SPLITS:
        buckets[split].sort(key=lambda s: int(s.sent_id))
    return buckets


def check(buckets: dict[str, list[Sentence]]) -> None:
    """
    Refuses a release that would move a published sentence or lose a word.

    :param dict buckets: The assembled files
    """
    membership = published_membership()
    for split, sentences in buckets.items():
        for sentence in sentences:
            if int(sentence.sent_id) > LAST_PUBLISHED_ID:
                continue
            if membership[sentence.sent_id] != split:
                raise ValueError(
                    f'sentence {sentence.sent_id} was published in '
                    f'{membership[sentence.sent_id]} and would move to {split}')

    documents: dict[str, set[str]] = {}
    for split, sentences in buckets.items():
        for sentence in sentences:
            if int(sentence.sent_id) > LAST_PUBLISHED_ID and sentence.document:
                documents.setdefault(sentence.document, set()).add(split)
    straddling = sorted(d for d, s in documents.items() if len(s) > 1)
    if straddling:
        raise ValueError(f'new documents split across files: {straddling}')

    all_new_docs = set(documents.keys())
    unknown = DEV_DOCUMENTS - all_new_docs
    if unknown:
        raise ValueError(f'DEV_DOCUMENTS contains unknown documents: {sorted(unknown)}')

    for split, sentences in buckets.items():
        got = (len(sentences), sum(s.words for s in sentences))
        if got != EXPECTED[split]:
            raise ValueError(
                f'{split} has {got[0]} sentences and {got[1]} words, '
                f'expected {EXPECTED[split][0]} and {EXPECTED[split][1]}')


def stage_release_metadata(out_dir: str) -> None:
    """Copies LICENSE.txt, CONTRIBUTING.md, and writes updated README.md to release dir."""
    for fname in ('LICENSE.txt', 'CONTRIBUTING.md'):
        src = os.path.join(PUBLISHED, fname)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(out_dir, fname))
            print(f'copied {fname} to {out_dir}')

    readme_content = """# Summary

UD_Polish-MPDT is a treebank of Middle Polish (17th–18th centuries). It is a rule-based conversion of the [Middle Polish Dependency Treebank](https://korba.edu.pl/treebank?lang=en) (Wieczorek, 2025) from its original annotation to the Universal Dependencies format. The MPDT sentences are sourced from the [KorBa corpus](https://korba.edu.pl/overview?lang=en) (Gruszczyński et al., 2022). 

# Introduction

The UD_Polish-MPDT treebank contains sentences from the Middle Polish period (17th–18th centuries). The material is drawn from the [KorBa corpus](https://korba.edu.pl/overview?lang=en) – The Electronic Corpus of 17th- and 18th-century Polish Texts – a large and diverse collection of Polish literature, scientific texts, official documents, press releases, and more from 1601–1772.

The syntactic annotations originate from the [Middle Polish Dependency Treebank](https://korba.edu.pl/treebank?lang=en), a project led by Aleksandra Wieczorek, which adds a dependency layer to a selected part of KorBa. The original MPDT annotation follows the conventions of the [Polish Dependency Bank (PDB)](https://zil.ipipan.waw.pl/PDB).

This UD release contains 2,515 sentences and approximately 59K syntactic words (58,560 surface tokens).

# Data

## Data Split

In line with the guidelines for treebanks of 20K–110K words, approximately 10K words are allocated to the test set, ~10% of the remaining data to the development set, and the rest to the training set.

The initial 2,018 sentences (v2.17) were randomly shuffled (using seed 42) and assigned to the three subsets based on word-count quotas. In subsequent releases, published sentence assignments remain strictly frozen. New material (MPDT_3) is assigned whole documents at a time to preserve document cohesion, topping up dev to 10% of the non-test material while keeping corpus-wide genre proportions:

| Set   | Sentences | Syntactic Words | Surface Tokens |
|-------|-----------|-----------------|----------------|
| Train | 1 876     | 44 346          | 43 816         |
| Dev   | 216       | 4 949           | 4 888          |
| Test  | 423       | 10 005          | 9 856          |
| Total | 2 515     | 59 300          | 58 560         |

## Genres / Document Structure

Sentence IDs are contiguous integers (1–2515). While the initial 2,018 sentences were sampled at the sentence level, new sentences are assigned by source document (tracked in the `orig_file_sentence` metadata comment, which records the KorBa document siglum). The treebank covers nonfiction, biblical texts, legal/administrative documents, fiction/belles-lettres, press/news, and poetry.

# Acknowledgments

We thank the original Middle Polish Dependency Treebank team, led by Dr. Aleksandra Wieczorek. The data was annotated by Aleksandra Wieczorek, Bożena Itoya, Emanuel Modrzejewski, and Martyna Sabała-Bolek. Programming support for data preparation was provided by Dorota Komosińska.

The conversion to the UD format was developed by Kamil Tomaszek as part of his M.A. thesis at the University of Warsaw, under the supervision of Dr. Alina Wróblewska (Institute of Computer Science, Polish Academy of Sciences).

# References

* Gruszczyński, Włodzimierz; Adamiec, Dorota; Bronikowska, Renata; Kieraś, Witold; Modrzejewski, Emanuel; Wieczorek, Aleksandra; Woliński, Marcin. 2022. “The Electronic Corpus of 17th- and 18th-century Polish Texts.” *Language Resources and Evaluation*, 56(1): 309-332. https://doi.org/10.1007/s10579-021-09549-1  
* Wieczorek, Aleksandra. 2025. “Towards the Middle Polish Dependency Treebank.” In *Native Language in the 21st Century: System, Communication Practices and Education*. V & R Unipress.

# Changelog

* 2026-11-15 v2.19
  * Added 497 sentences (12,027 words) from MPDT_3, bringing the treebank to 2,515 sentences (59,300 words).
  * Re-analyzed numeral expressions to align with UD Polish standards (`nummod:gov`, `det:numgov`, `det:nummod`, identifying numbers to `nmod`).
  * Standardized comparative relation subtypes (`obl:cmp`, `advcl:cmp`, `acl:cmp`, `nmod:cmp`).
  * Fixed whitespace and metadata text alignment across published sentences.
* 2026-05-15 v2.18
  * The :cmpr deprel subtype was renamed to :cmp.
* 2025-11-15 v2.17
  * Initial release in Universal Dependencies.

<pre>
=== Machine-readable metadata (DO NOT REMOVE!) ================================
Data available since: UD v2.17
License: CC BY-SA 4.0
Includes text: yes
Parallel: no
Genre: nonfiction bible legal fiction news poetry
Lemmas: manual native
UPOS: converted from manual
XPOS: automatic with corrections
Features: converted from manual
Relations: converted from manual
Contributors: Tomaszek, Kamil; Wróblewska, Alina; Wieczorek, Aleksandra
Contributing: elsewhere
Contact: kt.tomaszek@student.uw.edu.pl
===============================================================================
</pre>
"""
    readme_path = os.path.join(out_dir, 'README.md')
    with open(readme_path, 'w', encoding='utf-8') as f:
        f.write(readme_content.strip() + '\n')
    print(f'wrote {readme_path}')


def main() -> None:
    """Builds the release files, or explains why it will not."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default='data/release',
                        help='where to write the three files')
    parser.add_argument('--dry-run', action='store_true',
                        help='check and report without writing anything')
    args = parser.parse_args()

    buckets = build()
    try:
        check(buckets)
    except ValueError as error:
        print(f'refusing to build: {error}', file=sys.stderr)
        sys.exit(1)

    for split in SPLITS:
        sentences = buckets[split]
        print(f'{split}: {len(sentences)} sentences, '
              f'{sum(s.words for s in sentences)} words')
    if args.dry_run:
        return

    os.makedirs(args.out, exist_ok=True)
    for split in SPLITS:
        path = os.path.join(args.out, f'pl_mpdt-ud-{split}.conllu')
        with open(path, 'w', encoding='utf-8') as handle:
            for sentence in buckets[split]:
                handle.write(sentence.text())
        print(f'wrote {path}')
    stage_release_metadata(args.out)


if __name__ == '__main__':
    main()
