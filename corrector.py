"""
Corrector for MPDT CoNLL files.

This script corrects MPDT CoNLL file(s). It can be run with a single file
or a directory containing multiple files. If the "--test" argument is provided,
the script will run additional tests (using assertions) on the corrected lines.

Usage:
    python corrector.py <input_file_or_directory_path> <output_directory_path> [--test]

Example:
    python corrector.py data/MPDT_2000.conll data/corrected/
    python corrector.py data/original/ data/corrected/
    python corrector.py data/MPDT_2000.conll data/corrected/ --test (for that, you need to have tests/corrector_tests.py)

"""
import os
import re
import sys

# Gender values that may legitimately appear in the positional tag. 'mnanim'
# completes the masculine animacy split in the Korba 2.0 tagset used by MPDT_3;
# 'p1' and 'p2' are the plurale tantum genders.
GENDERS = ('manim1', 'manim2', 'mnanim', 'm', 'f', 'n', 'p1', 'p2')

# Flexemes whose positional tag carries a gender slot. The uninflected
# adjective flexemes (adja, adjp, adjc) are deliberately absent: their tags
# carry no slots at all.
GENDERED_POS = ('subst', 'depr', 'adj', 'adjnum', 'ppron3',
                'praet', 'plusq', 'ppas', 'ppasb', 'pact', 'pactb', 'ppraet', 'winien',
                'ger', 'num', 'numcol')


def correct_gender_and_neut(fields: list[str]) -> None:
    """
    Corrects the gender and accentability fields of a token, in place.

    Applied corrections:
      - 'zneut' is a typo for the accentability value 'neut'.
      - 'n2' is a withdrawn gender value, superseded by plain 'n'.
      - A positional tag claiming masculine gender while the FEATS column says
        neuter is a copy-paste error; FEATS is treated as authoritative.

    :param list[str] fields: The tab-separated fields of a CoNLL line, modified in place
    """
    if 'zneut' in fields[4] or 'zneut' in fields[5]:
        fields[4] = fields[4].replace('zneut', 'neut')
        fields[5] = fields[5].replace('zneut', 'neut')

    fields[4] = re.sub(r'\bn2\b', 'n', fields[4])
    fields[5] = re.sub(r'\bn2\b', 'n', fields[5])

    # NOTE: this used to test for ':m\t', which can never match because the line
    # has already been split on tabs. Anchor on the end of the field instead, so
    # that a tag-final ':m' is corrected as well as a medial ':m:'.
    feats = fields[5].split('|')
    if 'n' in feats:
        fields[4] = re.sub(r':m(?=:|$)', ':n', fields[4])


def correct_aglt_lemma(fields: list[str]) -> None:
    """
    Forces the lemma of an agglutinative clitic to 'być', in place.

    The aglt flexeme is the past-tense clitic of 'być' ('-m', '-ś', '-śmy',
    '-ście'), so that is its only possible lemma; 315 of the 316 aglt tokens in
    the treebank already say so. The one that does not (MPDT_2000 sentence 923,
    'ś') keeps its own surface form, which the UD validator rejects because 'ś'
    is not a documented auxiliary for Polish.

    :param list[str] fields: The tab-separated fields of a CoNLL line, modified in place
    """
    if fields[3].startswith('aglt') and fields[2] != 'być':
        fields[2] = 'być'


def correct_conll_line_fields(line: str) -> str:
    """
    Corrects a single CONLL line by adjusting the POS and feature columns.

    The fields are assumed to be:
      0: ID, 1: FORM, 2: LEMMA, 3: POS, 4: POS_FEATS, 5: FEATS, etc.

    Corrections applied:
      - The FEATS field (column 5) has error colons replaced with pipes, and the
        misspelt gender 'maniem1' replaced with 'manim1'.
      - Gender and accentability errors are corrected (see correct_gender_and_neut).
      - The lemma of an agglutinative clitic is forced to 'być'
        (see correct_aglt_lemma).
      - The POS field (column 3) is trimmed to remove any extra appended features
        (using the first element).
      - The POS_FEATS field (column 4) is split by colon; the features (everything
        after the first element) are compared with the features obtained from the
        FEATS field (column 5, split by "|").
      - If their lengths differ, the POS_FEATS field is rebuilt as
        POS + ":" + ":".join(feats_from_token).

    :param str line: A single line of a CoNLL file
    :return: The corrected line
    :rtype: str
    """
    fields = line.split('\t')

    # Normalise the FEATS separator before anything inspects the feature list.
    if ':' in fields[5]:
        fields[5] = fields[5].replace(':', '|')

    if 'maniem1' in fields[5]:
        fields[5] = fields[5].replace('maniem1', 'manim1')

    correct_gender_and_neut(fields)

    # Adjust POS (field 3)
    if ':' in fields[3]:
        fields[3] = fields[3].split(':')[0]

    correct_aglt_lemma(fields)

    # Extract features from POS_FEATS (field 4)
    pos_feats_parts = fields[4].split(':')
    feats_from_pos_feats = pos_feats_parts[1:] if len(pos_feats_parts) > 1 else []

    # Extract features from FEATS (field 5); if "_" then no features.
    feats_from_token = [] if fields[5] == '_' else fields[5].split('|')

    if len(feats_from_pos_feats) != len(feats_from_token):
        fields[4] = fields[3] + (':' + ':'.join(feats_from_token) if feats_from_token else '')

    return '\t'.join(fields)


def report_unknown_genders(lines: list[str]) -> list[str]:
    """
    Returns a report of tokens whose gender slot holds an unrecognised value.

    These are defects in the source annotation rather than something the
    corrector can repair -- there is no way to recover which gender was meant --
    so they are reported for the annotators instead of being silently dropped.

    :param list[str] lines: The corrected CoNLL lines
    :return: One human-readable line per offending token
    :rtype: list[str]
    """
    report = []
    sent = 1
    for line in lines:
        if line.strip() == '':
            sent += 1
            continue
        fields = line.rstrip('\r\n').split('\t')
        if len(fields) < 6 or fields[3] not in GENDERED_POS:
            continue
        values = [] if fields[5] == '_' else fields[5].split('|')
        unknown = [v for v in values if v not in GENDERS and not v.isalpha() and v.isdigit()]
        # A gendered flexeme with no recognised gender at all is the real signal.
        if not any(v in GENDERS for v in values):
            report.append(f'  sentence {sent}, token {fields[0]} {fields[1]!r}: '
                          f'no gender in {fields[4]!r}' + (f' (found {unknown})' if unknown else ''))
    return report


def process_conll_file(file_path: str, output_dir: str, test: bool = False) -> None:
    """
    Reads a CONLL file from file_path, applies corrections to each non-empty line,
    and writes the corrected file to output_dir with the same filename.

    :param str file_path: Path to the input CONLL file
    :param str output_dir: Directory where corrected file will be saved
    :param bool test: If True, runs validation tests on the corrected lines
    """
    print(f'Processing file: {file_path}')
    corrected_lines = []
    with open(file_path, encoding='utf-8') as infile:
        for line in infile:
            if line.strip() == "":
                corrected_lines.append("\n")
                continue
            # Correct the line
            corrected_lines.append(correct_conll_line_fields(line))

    unknown = report_unknown_genders(corrected_lines)
    if unknown:
        print(f'  {len(unknown)} token(s) with an unusable gender slot:')
        for entry in unknown:
            print(entry)

    # If testing is enabled, run assertions on the corrected lines.
    if test:
        from tests.corrector_tests import test_feats, test_feats_pos_combination, test_pos
        test_pos(corrected_lines)
        test_feats(corrected_lines)
        test_feats_pos_combination(corrected_lines)

    file_name = os.path.basename(file_path)
    output_path = os.path.join(output_dir, file_name)
    with open(output_path, 'w', encoding='utf-8') as outfile:
        outfile.writelines(corrected_lines)
    print(f'Corrected file saved as: {output_path}')


def main() -> None:
    """Main function."""
    if len(sys.argv) not in {3, 4}:
        print('Usage: python corrector.py <input_file_or_directory_path> <output_directory_path> [--test]')
        return

    input_path = sys.argv[1]
    output_path = sys.argv[2]
    test = len(sys.argv) == 4 and sys.argv[3] == '--test'

    if not os.path.exists(input_path):
        print(f'Input path {input_path} does not exist.')
        return

    os.makedirs(output_path, exist_ok=True)

    if os.path.isdir(input_path):
        for file in os.listdir(input_path):
            if file.endswith(".conll"):
                file_path = os.path.join(input_path, file)
                process_conll_file(file_path, output_path, test)
    else:
        process_conll_file(input_path, output_path, test)


if __name__ == '__main__':
    main()
