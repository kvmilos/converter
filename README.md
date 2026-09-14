# Middle Polish Dependency Treebank Converter

A tool for converting the Middle Polish Dependency Treebank (MPDT) from CoNLL format to Universal Dependencies (UD) CONLL-U format.

## Overview

This project provides utilities for converting dependency trees from traditional linguistic annotations to the Universal Dependencies framework. The converter handles:

- POS tag conversion (MPDT → UD)
- Morphological feature conversion
- Dependency relation conversion

## Project Structure

```
ud_converter/
├── converter.py
├── corrector.py
├── pyproject.toml
├── morphosyntax/
│   ├── pos_categories/
│   ├── helpers.py
│   ├── preconversion.py
│   ├── conversion.py
│   ├── postconversion.py
│   └── morphosyntax.py
├── dependency/
│   ├── structures/
│   ├── edges.py
│   ├── labels.py
│   ├── preconversion.py
│   ├── conversion.py
│   └── postconversion.py
├── utils/
│   ├── classes.py
│   ├── constants.py
│   ├── io.py
│   └── logger.py
├── tools/
│   ├── build_release.py   assembles the UD release files
│   ├── show_sentence.py   dumps one sentence across every layer
│   ├── audit_corrections.py
│   ├── korba1_oracle.py
│   └── stage_hunks.py
├── tests/
├── logs/
├── data/
│   ├── original/        MPDT as distributed, in CoNLL-X
│   ├── corrected_new/   output of corrector.py, input to converter.py
│   ├── meta/            sentence metadata, keyed by position
│   ├── ud/              output of converter.py, in CoNLL-U
│   └── release/         output of tools/build_release.py
└── MPDT.md
```

## The pipeline

Conversion runs in two steps. `corrector.py` normalises the source tags --
trimming the POS field, repairing the lemma of the agglutinate clitic, and
reporting any gender slot it cannot use -- and `converter.py` does the
conversion proper. The corrected files are an intermediate, not something to
edit by hand:

```
data/original/ --corrector.py--> data/corrected_new/ --converter.py--> data/ud/
```

Four corpora are converted from the same sources:

| Corpus | Sentences | Tokens | Notes |
| --- | ---: | ---: | --- |
| `MPDT_1` | 1,015 | 23,242 | KorBa 1 |
| `MPDT_2` | 1,003 | 24,031 | KorBa 2 tagset |
| `MPDT_2000` | 2,018 | 47,273 | MPDT_1 and MPDT_2 merged; the basis of the published UD release |
| `MPDT_3_v_0.1` | 497 | 12,027 | new material, partly migrated to Korba 2.0 tags |

## Usage

To convert a CoNLL file to UD CONLL-U format:

```
python converter.py input_file.conll output_file.conllu [meta_file.json] [--tags-only]
```

Arguments:
- `input_file.conll`: Path to input file in CoNLL format
- `output_file.conllu`: Path to output file in UD CONLL-U format
- `meta_file.json` (optional): Path to JSON file with metadata
- `--tags-only` (optional): Only convert POS tags, not dependency relations

## Usage of corrector.py

To correct a CoNLL MPDT file:

```
python corrector.py input_path output_dir [--test]
```

Arguments:
- `input_path`: Path to a directory containing CoNLL files, or to one specific ConLL file
- `output_dir`: Path to a directory for the output file(s) to be saved there
- `--test` (optional): Test the corrected file for valid POS tags, features, and feature-POS combinations

## Building the UD release

```
python -m tools.build_release [--out data/release] [--dry-run]
```

This assembles `pl_mpdt-ud-{train,dev,test}.conllu` from the converted corpora.
UD asks for a data split that is stable across releases, so the membership of
every already-published sentence is read out of the published files themselves
and cannot change; only the new material is assigned, whole documents at a time,
with enough going to `dev` to keep it at a tenth of what is not `test`. The
script refuses to write anything if a published sentence would move file, if a
new document would straddle two files, or if the sentence and word counts do not
come out as expected.

## Tests

```
python -m tests.conversion_tests
```

Each test converts a short fragment cut from a real MPDT sentence and asserts
something the Universal Dependencies validator would otherwise have to catch.
`corrector.py --test` additionally checks the corrected tags and features.

## Development Status

MPDT_1, MPDT_2, MPDT_2000 and MPDT_3 all convert with no errors from the
official UD validator at levels 1 to 5. For reference, the published
UD_Polish-MPDT release fails today's validator with 61 errors, all of them
obliques of nominals that should be `nmod`; those are fixed here.

What remains are validator warnings rather than errors, and they are the same
warnings the published release carries: `orphan-parent`, `fixed-gap` and
`pron-det-without-prontype`. Each reflects an analysis in the source that UD
would prefer to see differently, and correcting them means revisiting the source
annotation rather than the conversion.

## License

Code in this repository is released under the MIT License (see [LICENSE](LICENSE)).

## References

- [Universal Dependencies](https://universaldependencies.org/)
- [Middle Polish Dependency Treebank](https://korba.edu.pl/treebank)