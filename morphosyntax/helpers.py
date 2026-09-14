"""
Module for helper functions supporting morphosyntactic conversion.

This module provides utility functions specifically for the morphosyntax module,
particularly for handling gender, number, and other morphological features during
the conversion from MPDT to Universal Dependencies format.
"""
import logging

from utils.classes import Token
from utils.constants import FEATS_UPDATE as FU

logger = logging.getLogger('ud_converter.morphosyntax.helpers')

# Flexemes whose KorBa 1 `p1`/`p2` gender marks a plurale tantum rather than
# plain plural agreement. Derived from the KorBa 2.0 retagging of MPDT_1 inside
# MPDT_2000 (see tools/korba1_oracle.py): every one of the 64 `subst` tokens
# with `p2` became `n:pt`, and 17 of the 22 with `p1` became `m:pt`/`manim1:pt`,
# whereas not one of the 56 non-nominal tokens acquired `pt`.
KORBA1_PTAN_FLEXEMES = frozenset({'subst'})

# KorBa 2.0 dropped the gender slot from first- and second-person pronouns
# altogether (`ppron12:pl:dat:pri`), so the KorBa 1 value carries no information
# we are entitled to keep: `my`/`wy` have no gender.
KORBA1_GENDERLESS_FLEXEMES = frozenset({'ppron12'})


def update_korba1_plural_gender(t: Token, gender: str) -> None:
    """
    Maps the KorBa 1 plural agreement genders `p1` and `p2` onto UD features.

    KorBa 1 marks plural agreement with two "przymnogi" genders: `p1` for the
    masculine personal class and `p2` for everything else. These are *not*
    plurale tantum markers -- KorBa 2.0 replaced them with an ordinary gender
    plus a separate `pt` subgender, and only nouns ever received the `pt`.

    :param Token t: The token whose gender and number features to update
    :param str gender: Either ``'p1'`` or ``'p2'``
    """
    number = 'Ptan' if t.pos in KORBA1_PTAN_FLEXEMES else 'Plur'
    if t.pos in KORBA1_GENDERLESS_FLEXEMES:
        t.ufeats = {'Number': number}
    elif gender == 'p1':
        t.ufeats = {'Gender': 'Masc', 'Animacy': 'Hum', 'Number': number}
    else:
        t.ufeats = {'Gender': 'Neut', 'Number': number}


def update_gender_number(t: Token) -> None:
    """
    Updates the gender and number features of a token to UD format.

    This function maps Middle Polish gender and number features to their Universal
    Dependencies equivalents. It handles special cases such as:
    - Masculine animate vs inanimate distinctions
    - Pluralia tantum nouns
    - Gender-specific number agreement

    :param Token t: The token whose gender and number features to update
    """
    gender = t.feats.get('gender', None)
    number = t.feats['number']
    if gender == 'manim1':
        t.ufeats = {'Gender': 'Masc', 'Animacy': 'Hum', 'Number': FU[number]}
    elif gender == 'manim2':
        t.ufeats = {'Gender': 'Masc', 'Animacy': 'Nhum', 'Number': FU[number]}
    # Korba 2.0 completes the masculine animacy split with an explicit
    # inanimate value alongside the two animate ones.
    elif gender == 'mnanim':
        t.ufeats = {'Gender': 'Masc', 'Animacy': 'Inan', 'Number': FU[number]}
    elif gender == 'm':
        t.ufeats = {'Gender': 'Masc', 'Number': FU[number]}
    elif gender == 'f':
        t.ufeats = {'Gender': 'Fem', 'Number': FU[number]}
    elif gender == 'n':
        t.ufeats = {'Gender': 'Neut', 'Number': FU[number]}
    elif gender in ('p1', 'p2'):
        update_korba1_plural_gender(t, gender)
    else:
        # A missing or unrecognised gender is a defect in the source annotation
        # (MPDT_3 has a few tokens with a literal '0' in the gender slot).
        # Number is independent of it, so still record what we do know.
        logger.warning("S%-5s T%-5s- Unknown gender: '%s' in token '%s' with pos '%s'", t.sentence.id, t.id, gender, t.form, t.pos)
        if number in FU:
            t.ufeats = {'Number': FU[number]}
    if t.feats.get('subgender', None) == 'pt':
        t.ufeats = {'Number': 'Ptan'}
