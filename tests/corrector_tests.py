"""
Tests for the corrector module.

This module contains validation tests for CoNLL files to ensure they follow
the expected format and constraints. The tests verify:
- The POS (column 4) is a known POS tag
- Each feature in the FEATS column (column 6) is in feats_dict
- The features listed in the POS_FEATS column (column 5, after the first element)
    (via feats_dict mapping) are allowed for that POS
"""
from utils.constants import feats_dict, feats_of_pos


def test_pos(lines: list[str]) -> None:
    """
    Validates that every POS tag in the input is in the allowed set.

    :param lines: List of CoNLL format lines to validate
    :raises AssertionError: for invalid POS tags
    """
    for line in lines:
        if not line.strip():
            continue
        fields = line.split('\t')
        pos = fields[3]
        assert pos in feats_of_pos, f"POS {pos} is not in the allowed list: {list(feats_of_pos.keys())}"
    print("test_pos passed")


def test_feats(lines: list[str]) -> None:
    """
    Validates that every feature in the FEATS column is in the allowed set.

    :param lines: List of CoNLL format lines to validate
    :raises AssertionError: for invalid features
    """
    for line in lines:
        if not line.strip():
            continue
        fields = line.split('\t')
        feats_field = fields[5]
        if feats_field != "_" and feats_field:
            feats_list = feats_field.split("|")
            if feats_list:
                for feat in feats_list:
                    assert feat in feats_dict, f"Feature {feat} is not in feats_dict."
    print("test_feats passed")


def test_feats_pos_combination(lines: list[str]) -> None:
    """
    Validates that features from POS_FEATS are allowed for the given POS.

    Ensures that for each line, the features from the POS_FEATS field (field 5,
    after the POS) mapped via feats_dict are allowed for that specific POS tag
    according to the feats_of_pos dictionary.

    :param lines: List of CoNLL format lines to validate
    :raises AssertionError: for invalid feature-POS combinations
    """
    for line in lines:
        if not line.strip():
            continue
        fields = line.split('\t')
        pos = fields[3]
        pos_feats_field = fields[4]
        parts = pos_feats_field.split(":")
        if len(parts) > 1:
            feats_from_pos_feats = parts[1:]
            for feat in feats_from_pos_feats:
                mapped = feats_dict.get(feat)
                allowed = feats_of_pos.get(pos, [])
                assert mapped in allowed, f"Feature {feat} (mapped as {mapped}) is not allowed for POS {pos}."
    print("test_feats_pos_combination passed")


def test_line_correction_rules() -> None:
    """
    Validates individual correction rules applied by correct_conll_line_fields.

    Tests all defensive rules, including those that do not fire in the current
    corpora (feats-colon-to-pipe and maniem1-typo), to ensure they remain functional.
    """
    from corrector import correct_conll_line_fields

    # Rule: feats-colon-to-pipe (defensive rule)
    line = "1\tsłowo\tsłowo\tsubst\tsubst:sg:nom:n\tsg:nom:n\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert corrected.split('\t')[5] == "sg|nom|n", f"Expected pipe in FEATS: {corrected}"

    # Rule: maniem1-typo (defensive rule)
    line = "1\tpan\tpan\tsubst\tsubst:sg:nom:manim1\tsg|nom|maniem1\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert corrected.split('\t')[5] == "sg|nom|manim1", f"Expected manim1: {corrected}"

    # Rule: zneut-typo
    line = "1\tgo\ton\tppron3\tppron3:sg:acc:m:ter:zneut:npraep\tsg|acc|m|ter|zneut|npraep\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert "zneut" not in corrected and "neut" in corrected.split('\t')[4], f"Expected neut: {corrected}"

    # Rule: n2-withdrawn
    line = "1\tvotum\tvotum\tsubst\tsubst:sg:nom:n2\tsg|nom|n2\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert corrected.split('\t')[4] == "subst:sg:nom:n" and corrected.split('\t')[5] == "sg|nom|n"

    # Rule: gender-m-vs-feats-n
    line = "1\tzwyczajne\tzwyczajny\tadj\tadj:pl:nom:m:pos\tpl|nom|n|pos\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert corrected.split('\t')[4] == "adj:pl:nom:n:pos"

    # Rule: pos-trim
    line = "1\tzniszczonych\tzniszczyć\tppas:pl:gen:f\tppas:pl:gen:f:perf:aff:pos\tpl|gen|f|perf|aff|pos\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert corrected.split('\t')[3] == "ppas"

    # Rule: aglt-lemma
    line = "1\tś\tś\taglt\taglt:sg:sec:imperf:nwok\tsg|sec|imperf|nwok\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert corrected.split('\t')[2] == "być"

    # Rule: tag-feats-resync
    line = "1\tkoniu\tkoń\tsubst\tsubst\tsg|loc|m\t0\troot\t_\t_"
    corrected = correct_conll_line_fields(line)
    assert corrected.split('\t')[4] == "subst:sg:loc:m"

    print("test_line_correction_rules passed")


if __name__ == '__main__':
    test_line_correction_rules()
