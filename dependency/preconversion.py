"""
Module for preprocessing dependency conversion from MPDT to UD.

This module handles preliminary adjustments to tokens before the main
dependency structure conversion takes place, such as correcting POS tags
based on syntactic context.
"""
from utils.classes import Sentence
from utils.constants import IMPERATIVE_PARTICLES
from utils.logger import ChangeCollector

# Two-word coordinators, given as (lemma of the conjunction, lemma of the second
# half). They are the Polish analogue of Swedish `vare sig`, which the UD page on
# `fixed` cites by name, and belong together as a `cc` plus a `fixed` dependent.
#
# The annotators recorded them inconsistently: most are labelled `mwe` in the
# source and the converter then builds the right tree unaided, but a handful were
# typed `adjunct` or `adjunct_emph` and came out as emphatic adverbials instead.
# Normalising the label here is what makes the general pass apply to all of them,
# and is why none of these needed a hand-written correction.
CORRELATIVE_COORDINATORS = frozenset({
    ('abo', 'li'), ('abo', 'też'), ('albo', 'li'), ('albo', 'też'),
    ('ale', 'i'), ('ale', 'też'), ('bądź', 'to'), ('bądź', 'też'),
    ('czy', 'li'), ('czy', 'to'), ('czyli', 'to'), ('jak', 'i'),
    ('jako', 'i'), ('jako', 'to'), ('jako', 'też'), ('oraz', 'i'),
    ('tak', 'i'),
})


def normalise_correlative_coordinators(s: Sentence) -> None:
    """
    Labels the second half of a two-word coordinator ``mwe``.

    Only an immediately following token that the annotator already attached to
    the conjunction qualifies, so an unrelated `to` or `i` elsewhere in the
    sentence is never caught.

    :param Sentence s: The sentence containing tokens to preprocess
    """
    for t in s.tokens:
        partner = t.next
        if (partner is None or partner.dep_label == 'mwe'
                or partner.gov is not t
                or (t.lemma, partner.lemma) not in CORRELATIVE_COORDINATORS):
            continue
        ChangeCollector.record(t.sentence.id, partner.id,
                               f"'{t.form} {partner.form}' is a two-word coordinator, so "
                               f"'{partner.form}' is relabelled from '{partner.dep_label}' to 'mwe'",
                               module="preconversion.correlatives")
        partner.dep_label = 'mwe'



def preconversion(s: Sentence) -> None:
    """
    Performs preprocessing adjustments before dependency conversion.

    This function applies a series of rules to adjust token properties based
    on syntactic context, ensuring that the subsequent dependency conversion
    steps have the correct input. It handles cases like:
    1. Adding features to subordinating conjunctions in comparative constructions
    2. Correcting POS tags for auxiliary verbs that function as main verbs
    3. Ensuring proper identification of auxiliaries

    :param Sentence s: The sentence containing tokens to preprocess
    """
    normalise_correlative_coordinators(s)
    for t in s.tokens:
        if not (t.upos == 'VERB' and t.dep_label == 'aux'):
            if (
                t.gov and t.upos == 'SCONJ'
                and t.lemma in ['jak', 'jakby']
                and t.dep_label == 'adjunct_compar'
            ):
                old_feats = t.ufeats.copy() if hasattr(t, 'ufeats') else None
                t.ufeats = {'ConjType': 'Comp'}
                ChangeCollector.record(t.sentence.id, t.id, f"ufeats changed from {old_feats} to {t.ufeats}", module="preconversion1")

            elif (t.upos == 'AUX' and t.pos not in ['aglt', 'cond']
                  and not t.dep_label.startswith('aux') and t.lemma not in ['to', 'by'] + IMPERATIVE_PARTICLES
                  and len(t.children) > 0 and (not t.children_with_ud_label('conj') or len(t.children_with_ud_label('conj')) > 1)
                  and (not t.children_with_ud_label('cc') or len(t.children_with_ud_label('cc')) > 1)
            ):
                if (not t.children_with_label('pd') or len(t.children_with_label('pd')) > 1):
                    old_upos = t.upos
                    t.upos = 'VERB'
                    ChangeCollector.record(t.sentence.id, t.id, f"upos changed from {old_upos} to {t.upos}", module="preconversion2")

            elif (t.upos == 'AUX' and t.pos not in ['aglt', 'cond']
                  and not t.children and t.lemma == 'być'
                  and t.dep_label != 'aglt' and not t.dep_label.startswith('aux')
            ):
                if t.super_gov_via_label('conjunct'):
                    if not t.super_gov_via_label('conjunct')[1].dep_label.startswith('aux') and (not t.children_with_label('pd') or len(t.children_with_label('pd')) > 1): # type: ignore
                        old_upos = t.upos
                        t.upos = 'VERB'
                        ChangeCollector.record(t.sentence.id, t.id, f"upos changed from {old_upos} to {t.upos}", module="preconversion3")
                else:
                    old_upos = t.upos
                    t.upos = 'VERB'
                    ChangeCollector.record(t.sentence.id, t.id, f"upos changed from {old_upos} to {t.upos}", module="preconversion4")
