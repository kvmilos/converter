"""
Module for the conversion of numeral phrases to Universal Dependencies format.

This module handles the conversion of various types of numeral phrases:
- Standard numeral phrases
- Coordinated numeral phrases
- Multiword expression numeral phrases
- Named entity numeral phrases

Each type requires specific structural transformations to conform to UD guidelines.
"""
from dependency.labels import convert_label as cl
from utils.classes import Sentence, Token
from utils.logger import ChangeCollector

# Source flexemes that head a quantifying phrase. `dig` covers numerals written
# in digits or Roman numerals and `numcol` the collective numerals (`dwoje`,
# `oboje`); both govern their noun exactly as `num` does, so all three have to
# be inverted to make the noun the head. MPDT.md section 0 maps `dig` to `num`.
NUMERAL_FLEXEMES = frozenset({'num', 'dig', 'numcol'})

# A complement headed by a preposition is not a quantified noun -- it is an
# adjunct that happens to hang off the numeral, as in the cross-reference
# "o czym 1388" -- so inverting it would make the preposition the phrase head.
NON_QUANTIFIABLE_FLEXEMES = frozenset({'prep'})


def quantified_complement(t: Token) -> Token | None:
    """
    Returns the single quantified complement of a numeral, if it has one.

    :param Token t: The numeral Token
    :return: The complement Token, or None if there is not exactly one usable one
    :rtype: Token | None
    """
    comp = t.children_with_label('comp')
    if len(comp) != 1 or comp[0].pos in NON_QUANTIFIABLE_FLEXEMES:
        return None
    return comp[0]


def convert_numeral(s: Sentence) -> None:
    """
    Converts numeral phrases from MPDT format to UD format.

    This function identifies different types of numeral phrases and applies
    the appropriate conversion function based on the syntactic context.

    :param Sentence s: The sentence to convert
    """
    for t in s.tokens:
        if t.pos in NUMERAL_FLEXEMES:
            if quantified_complement(t):
                standard_numeral(t)
                ChangeCollector.record(t.sentence.id, t.id, f"Converted standard numeral phrase: '{t.form}'", module="structures.numeral")
            elif t.gov and (t.gov.upos == 'CCONJ' or (t.gov.upos == 'PUNCT' and t.dep_label == 'conjunct')) and t.gov.children_with_label('comp'):
                coordinated_numeral(t)
                ChangeCollector.record(t.sentence.id, t.id, f"Converted coordinated numeral phrase: '{t.form}'", module="structures.numeral")
            # The accessor answers with a pair, and a pair of Nones is still a
            # pair, so a numeral with no complement at all comes in here and
            # finds nothing to work with. Tightening the test to the second
            # element would let such a numeral fall through to the named-entity
            # branch below, which re-heads the date expressions of twelve
            # sentences; whether that is an improvement is a question about
            # dates, not about this dispatch, so the test is left as it is.
            elif t.super_child_edge_with_label_via_label('comp', 'mwe'):
                mwe_numeral(t)
                ChangeCollector.record(t.sentence.id, t.id, f"Converted MWE numeral phrase: '{t.form}'", module="structures.numeral")
            # The branch below is unreachable for the same reason, which the
            # checker can see and is told to allow.
            elif t.children_with_label('ne') and len(t.children_with_label('ne')) == 1:  # type: ignore[unreachable]
                ne_numeral(t)
                ChangeCollector.record(t.sentence.id, t.id, f"Converted NE numeral phrase: '{t.form}'", module="structures.numeral")
            elif t.children:
                # It has dependents but none of the shapes a quantifying phrase
                # takes, so the phrase is left as the source built it and the
                # label table decides. A numeral with no dependents at all -- a
                # year, a page number, a figure -- needs no conversion and is
                # not worth a line in the log.
                ChangeCollector.record(t.sentence.id, t.id, f"No conversion for numeral phrase: '{t.form}'", module="structures.numeral", level='WARNING')


def standard_numeral(t: Token) -> None:
    """
    Converts standard numeral phrases to UD format.

    In standard numeral phrases, the complement becomes the head in UD,
    and the numeral becomes a modifier of the complement.

    :param Token t: The numeral Token to convert
    """
    comp_t = quantified_complement(t)
    if comp_t is None:
        return
    if t.gov2_id and t.gov2_id != '_':
        ChangeCollector.record(t.sentence.id, comp_t.id, f"Setting ugov of {comp_t.id} to {t.gov2_id} and the non-UD label to '{t.dep_label}'", module="structures.numeral1", level='DEBUG')
        comp_t.ugov_id = t.gov2_id
        comp_t.gov_id = t.gov2_id
        comp_t.udep_label = '_'
        comp_t.dep_label = t.dep_label

    # Roothood has just passed to the noun, so the numeral's own 'root' label is
    # stale. Clearing it lets numeral_label assign a dependent relation; any
    # other pre-existing label is unexpected and still warns.
    if t.udep_label == 'root':
        t.udep_label = '_'
    label = numeral_label(t, comp_t)
    ChangeCollector.record(t.sentence.id, t.id, f"Setting ugov of {t.id} to {comp_t.id} with label {label}", module="structures.numeral2", level='DEBUG')
    t.ugov = comp_t
    t.gov = comp_t
    t.udep_label = label
    for c in t.children2:
        if c != comp_t and c.dep_label not in ['mwe', 'adjunct_compar']:
            if int(c.id) < int(t.id):
                if (
                    c.lemma in [
                        'ani', 'aż', 'blisko', 'bodaj', 'co', 'dopiero', 'jedynie', 'jeszcze', 'chociaż', 'coraz', 'jak',
                        'już', 'najwyżej', 'naprawdę', 'nawet', 'niemal', 'niespełna', 'około', 'ponad', 'prawie', 'przeszło',
                        'przynajmniej', 'raptem', 'tak', 'tylko', 'z', 'za', 'zaledwie', 'zapewne', 'zbyt', 'znacznie'
                    ]
                    and c.upos in ['PART', 'X']
                    and c.dep_label in ['adjunct', 'adjunct_emph']
                ):
                    pass
                elif (c.lemma in ['jakiś', 'jaki', 'ten', 'wszystek'] and c.upos == 'DET' and c.dep_label == 'adjunct'):
                    pass
                else:
                    ChangeCollector.record(t.sentence.id, c.id, f"Setting ugov of {c.id} to {comp_t.id} with label {cl(c)}", module="structures.numeral3", level='DEBUG')
                    c.udep_label = cl(c)
                    c.gov = comp_t
                    c.ugov = comp_t
            else:
                ChangeCollector.record(t.sentence.id, c.id, f"Setting ugov of {c.id} to {t.id} with label {cl(c)}", module="structures.numeral3.5", level='DEBUG')
                c.udep_label = cl(c)
                c.gov = comp_t
                c.ugov = comp_t



def coordinated_numeral(t: Token) -> None:
    """
    Converts coordinated numeral phrases to UD format.

    In coordinated numeral phrases, the complement becomes the head,
    and the coordination structure is reattached to the complement.

    :param Token t: The numeral Token to convert
    """
    if t.gov:
        comp = t.gov.children_with_label('comp')
        if len(comp) != 1:
            ChangeCollector.record(t.sentence.id, t.id, f"Expected 1 comp child, got {len(comp)} for coordinated numeral phrase: '{t.form}'", module="structures.numeral", level='WARNING')
            return
        comp_t = comp[0]
        if t.gov.gov:
            ChangeCollector.record(t.sentence.id, comp_t.id, f"Setting ugov of {comp_t.id} to {t.gov.gov.id} with label {t.gov.dep_label} and ulabel {t.gov.udep_label}", module="structures.numeral4", level='DEBUG')
            comp_t.ugov = t.gov.gov
            comp_t.gov = t.gov.gov
            comp_t.udep_label = t.gov.udep_label
            comp_t.dep_label = t.gov.dep_label
            label = numeral_label(t, comp_t)
            ChangeCollector.record(t.sentence.id, t.gov.id, f"Setting ugov of {t.gov.id} to {comp_t.id} with label {t.dep_label} and ulabel {label}", module="structures.numeral5", level='DEBUG')
            t.gov.ugov = comp_t
            t.gov.gov = comp_t
            t.gov.udep_label = label
            t.gov.dep_label = t.gov.dep_label
        else:
            ChangeCollector.record(t.sentence.id, t.id, f"No governor for coordinated numeral phrase: '{t.form}'", module="structures.numeral", level='WARNING')
    else:
        ChangeCollector.record(t.sentence.id, t.id, f"No governor for coordinated numeral phrase: '{t.form}'", module="structures.numeral", level='WARNING')


def mwe_numeral(t: Token) -> None:
    """
    Converts multiword expression numeral phrases to UD format.

    In MWE numeral phrases, the multiword expression becomes the head,
    and the numeral becomes a modifier of the MWE.

    :param Token t: The numeral Token to convert
    """
    mwe = t.super_child_edge_with_label_via_label('comp', 'mwe')[1]
    if t.gov and mwe:
        ChangeCollector.record(t.sentence.id, mwe.id, f"Setting ugov of {mwe.id} to {t.gov.id} with label {cl(t)}", module="structures.numeral6", level='DEBUG')
        mwe.gov = t.gov
        mwe.ugov = t.gov
        mwe.dep_label = t.dep_label
        mwe.udep_label = t.udep_label
    if not mwe:
        # The dispatch admits a numeral with no complement at all, so reaching
        # this point means there was nothing to convert rather than that a
        # conversion failed.
        return
    label = numeral_label(t, mwe)
    ChangeCollector.record(t.sentence.id, t.id, f"Setting ugov of {t.id} to {mwe.id} with label {label}", module="structures.numeral7", level='DEBUG')
    t.gov = mwe
    t.ugov = mwe
    t.udep_label = label


def ne_numeral(t: Token) -> None:
    """
    Converts named entity numeral phrases to UD format.

    In named entity numeral phrases, the named entity becomes the head,
    and the numeral becomes a flat modifier of the named entity.

    :param Token t: The numeral Token to convert
    """
    ne = t.children_with_label('ne')
    if len(ne) != 1:
        ChangeCollector.record(t.sentence.id, t.id, f"Expected 1 ne child, got {len(ne)} for named entity numeral phrase: '{t.form}'", module="structures.numeral", level='WARNING')
        return
    ne_t = ne[0]
    if t.gov:
        ChangeCollector.record(t.sentence.id, ne_t.id, f"Setting ugov of {ne_t.id} to {t.gov.id} with label {cl(t)}", module="structures.numeral8", level='DEBUG')
        ne_t.gov = t.gov
        ne_t.ugov = t.gov
        ne_t.dep_label = t.dep_label
        ne_t.udep_label = t.udep_label
    ChangeCollector.record(t.sentence.id, t.id, f"Setting ugov of {t.id} to {ne_t.id} with label nummod:flat", module="structures.numeral9", level='DEBUG')
    t.gov = ne_t
    t.ugov = ne_t
    t.udep_label = 'nummod:flat'


def governs_quantified_noun(t: Token, head: Token) -> bool:
    """
    Tests whether a numeral imposes the genitive on the noun it quantifies.

    Polish numerals from five upwards behave like heads in the direct cases:
    they stand in the nominative or accusative and force the counted noun into
    the genitive (`pięć ksiąg`). In the oblique cases the numeral instead agrees
    with the noun (`pięciu księgom`). UD marks only the first pattern, with the
    `:gov` subtypes.

    :param Token t: The numeral Token
    :param Token head: The noun the numeral quantifies
    :return: True if the numeral governs rather than agrees
    :rtype: bool
    """
    return t.ufeats.get('Case') in ('Nom', 'Acc') and head.ufeats.get('Case') == 'Gen'


def numeral_label(t: Token, head: Token) -> str:
    """
    Determines the appropriate UD dependency label for a numeral token.

    :param Token t: The numeral Token to label
    :param Token head: The token the numeral will be attached to
    :return: One of 'nummod', 'nummod:gov', 'det:nummod' or 'det:numgov'
    :rtype: str
    """
    if t.udep_label != '_':
        ChangeCollector.record(t.sentence.id, t.id, f"No label for numeral phrase: '{t.form}', {t.upos}", module="structures.numeral", level='WARNING')
        return '_'
    governs = governs_quantified_noun(t, head)
    if t.upos == 'NUM':
        return 'nummod:gov' if governs else 'nummod'
    if t.upos == 'DET':
        return 'det:numgov' if governs else 'det:nummod'
    return t.udep_label
