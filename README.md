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
├── tests/
├── logs/
├── data/
│   ├── meta/
│   ├── MPDT/
│   └── ud/
└── MPDT.md
```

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

## Development Status

The first version of the converter is complete. Further improvements and additional features may be added in future releases.

## License

Code in this repository is released under the MIT License (see [LICENSE](LICENSE)).

## References

- [Universal Dependencies](https://universaldependencies.org/)
- [Middle Polish Dependency Treebank](https://korba.edu.pl/treebank)