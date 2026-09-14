"""
Module for verb POS-specific conversion.

This module handles the conversion of various verb forms from the Middle Polish
Dependency Treebank format to Universal Dependencies tags and features, including
different tenses, moods, aspects, and verbal forms.
"""
from morphosyntax.helpers import update_gender_number as gn
from utils.classes import Token
from utils.constants import FEATS_UPDATE as FU


def fin(t: Token) -> None:
    """Converts a fin."""
    if t.lemma in ['być', 'bywać']:
        t.upos = 'AUX'
    else:
        t.upos = 'VERB'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Fin', 'Number': FU[t.feats['number']],
                'Person': FU[t.feats['person']], 'Mood': 'Ind', 'Voice': 'Act', 'Tense': 'Fut' if t.feats['aspect'] == 'perf' else 'Pres'}


def bedzie(t: Token) -> None:
    """Converts a bedzie."""
    t.upos = 'VERB'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Fin', 'Number': FU[t.feats['number']],
                'Person': FU[t.feats['person']], 'Mood': 'Ind', 'Tense': 'Fut', 'Voice': 'Act'}


def praet(t: Token) -> None:
    """Converts a praet."""
    if t.lemma in ['być', 'bywać']:
        t.upos = 'AUX'
    else:
        t.upos = 'VERB'
    gn(t)
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Fin', 'Tense': 'Past', 'Voice': 'Act', 'Mood': 'Ind'}
    # Whether the form keeps the stem that can carry the agglutinative clitic:
    # 'mógł' beside 'móg', 'przyniósł' beside 'przynios'. The tagset marks it on
    # the l-participle alone, and UD permits the feature on a VERB alone -- no
    # form of 'być' is tagged for it, so the two never conflict.
    if t.feats.get('agglutination') and t.upos == 'VERB':
        t.ufeats = {'Agglutination': FU[t.feats['agglutination']]}


def impt(t: Token) -> None:
    """Converts an impt."""
    if t.lemma in ['być', 'bywać']:
        t.upos = 'AUX'
    else:
        t.upos = 'VERB'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Fin', 'Person': FU[t.feats['person']], 'Mood': 'Imp', 'Voice': 'Act', 'Number': FU[t.feats['number']]}


def imps(t: Token) -> None:
    """Converts an imps."""
    t.upos = 'VERB'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'Mood': 'Ind', 'Person': '0', 'Tense': 'Past', 'VerbForm': 'Fin', 'Voice': 'Act'}


def inf(t: Token) -> None:
    """Converts an inf."""
    if t.lemma in ['być', 'bywać']:
        t.upos = 'AUX'
    else:
        t.upos = 'VERB'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Inf', 'Voice': 'Act'}


def ger(t: Token) -> None:
    """Converts a ger."""
    t.upos = 'NOUN'
    gn(t)
    t.ufeats = {'Case': FU[t.feats['case']], 'Aspect': FU[t.feats['aspect']], 'Polarity': 'Neg' if t.feats['negation'] == 'neg' else 'Pos', 'VerbForm': 'Vnoun'}


def pcon(t: Token) -> None:
    """Converts a pcon."""
    if t.lemma in ['być', 'bywać']:
        t.upos = 'AUX'
    else:
        t.upos = 'VERB'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Conv', 'Voice': 'Act', 'Tense': 'Pres'}


def pant(t: Token) -> None:
    """Converts a pant."""
    if t.lemma in ['być', 'bywać']:
        t.upos = 'AUX'
    else:
        t.upos = 'VERB'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Conv', 'Voice': 'Act', 'Tense': 'Past'}


def _degree(t: Token) -> str:
    """
    Returns the UD Degree of an adjectival participle.

    The degree slot is optional on participles: MPDT_2000 spells it out
    (``ppraet:sg:nom:m:perf:aff:pos``) but MPDT_1, MPDT_2 and MPDT_3 leave it
    off (``ppraet:sg:nom:m:perf:aff``). Positive is the value MPDT_2000 filled
    in when it was normalised, and the only one attested on participles, so use
    it as the default.
    """
    return FU[t.feats.get('degree', 'pos')]


def pact(t: Token) -> None:
    """Converts a pact."""
    t.upos = 'ADJ'
    gn(t)
    t.ufeats = {'Case': FU[t.feats['case']], 'Aspect': FU[t.feats['aspect']], 'Degree': _degree(t),
                'Polarity': 'Neg' if t.feats['negation'] == 'neg' else 'Pos', 'VerbForm': 'Part', 'Voice': 'Act'}


def pactb(t: Token) -> None:
    """Converts a pactb."""
    pact(t)
    t.ufeats['Variant'] = 'Short'


def ppas(t: Token) -> None:
    """Converts a ppas."""
    t.upos = 'ADJ'
    gn(t)
    t.ufeats = {'Case': FU[t.feats['case']], 'Aspect': FU[t.feats['aspect']], 'Degree': _degree(t),
                'Polarity': 'Neg' if t.feats['negation'] == 'neg' else 'Pos', 'VerbForm': 'Part', 'Voice': 'Pass'}


def ppasb(t: Token) -> None:
    """Converts a ppasb."""
    ppas(t)
    t.ufeats['Variant'] = 'Short'


def ppraet(t: Token) -> None:
    """Converts a ppraet."""
    t.upos = 'ADJ'
    gn(t)
    t.ufeats = {'Case': FU[t.feats['case']], 'Aspect': FU[t.feats['aspect']], 'Degree': _degree(t),
                'Polarity': 'Neg' if t.feats['negation'] == 'neg' else 'Pos', 'VerbForm': 'Part', 'Voice': 'Pass'}


def fut(t: Token) -> None:
    """Converts a fut."""
    t.upos = 'AUX'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Fin', 'Number': FU[t.feats['number']],
                'Person': FU[t.feats['person']], 'Mood': 'Ind', 'Tense': 'Fut'}


def plusq(t: Token) -> None:
    """Converts a plusq."""
    praet(t)


def aglt(t: Token) -> None:
    """Converts a aglt."""
    t.upos = 'AUX'
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'Number': FU[t.feats['number']],
                'Person': FU[t.feats['person']], 'Variant': 'Long' if t.feats['vocalicity'] == 'wok' else 'Short'}


def winien(t: Token) -> None:
    """Converts a winien."""
    t.upos = 'VERB'
    gn(t)
    t.ufeats = {'Aspect': FU[t.feats['aspect']], 'VerbForm': 'Fin', 'Tense': 'Pres',
                'Voice': 'Act', 'Mood': 'Ind', 'VerbType': 'Mod'}


def pred(t: Token) -> None:
    """Converts a pred."""
    if t.lemma == 'to':
        t.upos = 'AUX'
    else:
        t.upos = 'VERB'
    t.ufeats = {'Mood': 'Ind', 'Tense': 'Pres', 'VerbForm': 'Fin', 'VerbType': 'Quasi'}
