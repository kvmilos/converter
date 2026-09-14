"""
Module for pronoun POS-specific conversion.
"""
from morphosyntax.helpers import update_gender_number as gn
from utils.classes import Token
from utils.constants import FEATS_UPDATE as FU


def ppron(t: Token) -> None:
    """Helper function for converting a personal pronoun."""
    t.upos = 'PRON'
    t.ufeats = {'PronType': 'Prs', 'Case': FU[t.feats['case']], 'Person': FU[t.feats['person']]}


def ppron12(t: Token) -> None:
    """Converts a ppron12."""
    ppron(t)
    t.ufeats = {'Number': FU[t.feats['number']]}
    if 'accentability' in t.feats:
        if t.feats['accentability'] == 'akc':
            t.ufeats = {'Variant': 'Long'}
        else:
            t.ufeats = {'Variant': 'Short'}


def ppron3(t: Token) -> None:
    """
    Converts a ppron3.

    The last two slots of the tag are optional in practice: Korba leaves them
    off some third person pronouns, and the corrector does not fill them in.
    Read them when they are there and say nothing when they are not, as the
    first and second person conversion already does -- a missing slot is not
    worth a crash.
    """
    ppron(t)
    gn(t)
    if 'post-prepositionality' in t.feats:
        t.ufeats = {'PrepCase': FU[t.feats['post-prepositionality']]}
    if 'accentability' in t.feats:
        if t.feats['accentability'] == 'akc':
            t.ufeats = {'Variant': 'Long'}
        else:
            t.ufeats = {'Variant': 'Short'}


def siebie(t: Token) -> None:
    """Converts a siebie."""
    t.upos = 'PRON'
    t.ufeats = {'PronType': 'Prs', 'Reflex': 'Yes', 'Case': FU[t.feats['case']]}
