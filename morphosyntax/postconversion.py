"""
Module for post-processing after the main tag conversion.

This module handles tasks that need to be performed after the main POS and feature
conversion, such as handling multiword expressions and space-after annotations.
"""
import logging
from collections.abc import Callable

from utils.classes import Sentence, Token
from utils.logger import ChangeCollector

logger = logging.getLogger('ud_converter.morphosyntax.postconversion')


# Editorial sic markers, folio marks, or manuscript spelling variations that
# occur in the recorded text metadata but were never tokenised in the FORM
# column. Normalising these strings aligns token forms with the text, ensuring
# accurate SpaceAfter detection and preventing corrupted surface text reconstruction.
METADATA_TEXT_FIXES: dict[str, str] = {
    'Hrabia de Combden': 'Hrabi de Combden',
    'tatarskich s,': 'tatarskich,',
    'zniszczenim (s).': 'zniszczenim.',
    'wielo kosztownych statuy.': 'wielo kosztownych statuj.',
    'promieniami otoczone,': 'promieniami otoczona,',
    'onę piękrzycie/': 'onę piększycie/',
    'dla wojska wiozę Owi się modlą narzekają.': 'dla wojska wiozę.',
}


def post_conversion(s: Sentence, meta: dict[str, str]) -> None:
    """
    Handles post-processing tasks after the main tag conversion.

    This function orchestrates various post-conversion processes including
    multiword expression handling and space-after annotations.

    :param Sentence s: The sentence to process
    :param meta: Metadata dictionary with additional information for the conversion
    """
    if 'text' in meta:
        for k, v in METADATA_TEXT_FIXES.items():
            if k in meta['text']:
                meta['text'] = meta['text'].replace(k, v)
    text = meta.get("text")
    correction(s)
    add_mwe(s, text)
    add_no_space_misc(s, text)
    sync_meta_text(s, meta)


def correction(s: Sentence) -> None:
    """
    Applies corrections to the sentence's tokens based on specific rules.

    This function checks for auxiliary verbs with 'aux' dep label and changes their UPOS tag from 'VERB' to 'AUX'.
    It also records the changes made for each token.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if t.upos == 'VERB' and t.dep_label == 'aux':
            old_upos = t.upos
            t.upos = 'AUX'
            ChangeCollector.record(t.sentence.id, t.id, f"upos changed from {old_upos} to {t.upos}", module="postconversion")
        if t.ufeats.get('Aspect') == 'XXX':
            ufeats2 = {k: v for k, v in t.ufeats.items() if k != 'Aspect'}
            t.ufeats.clear()
            t.ufeats = ufeats2


def add_mwe(s: Sentence, text: str | None) -> None:
    """
    Adds multiword tokens (MWEs) to the sentence.

    This function identifies multiword expressions based on the original text
    and creates special multiword tokens. The new multiword token is inserted
    at the beginning of the group in the sentence's token list.

    :param Sentence s: The sentence to process
    :param str text: The original text of the sentence
    """
    if not text:
        return

    new_tokens = []
    tokens = s.tokens
    pointer = 0
    i = 0
    while i < len(tokens):
        current_token = tokens[i]
        pos = text.find(current_token.form, pointer)
        if pos == -1:
            new_tokens.append(current_token)
            i += 1
            continue
        pointer = pos + len(current_token.form)
        group = [current_token]
        while i + 1 < len(tokens) and pointer < len(text):
            next_char = text[pointer]
            if next_char == ' ':
                break
            elif current_token.upos == 'PUNCT' or tokens[i + 1].upos not in ['AUX', 'PART'] and (tokens[i + 1].upos != 'PRON' or 'Variant' not in tokens[i + 1].ufeats or tokens[i + 1].ufeats['Variant'] != 'Short'):
                break
            i += 1
            next_token = tokens[i]
            group.append(next_token)
            pointer += len(next_token.form)
        if len(group) > 1:
            first = group[0]
            last = group[-1]
            mwe_token = Token('mwe')
            mwe_token.id = f'{first.id}-{last.id}'
            mwe_token.form = ''.join(t.form for t in group)
            mwe_token.umisc = {'Translit': ''.join(t.umisc.get('Translit', t.form) for t in group)}
            mwe_token.sentence = s
            new_tokens.append(mwe_token)
            new_tokens.extend(group)
        else:
            new_tokens.append(current_token)
        i += 1
    s.tokens = new_tokens
    s.dict_by_id = {token.id: token for token in new_tokens}


def add_no_space_misc(s: Sentence, text: str | None) -> None:
    """
    Adds SpaceAfter=No to UD misc for tokens that are not followed by a space.

    This function analyzes the original text to determine which tokens are not
    followed by spaces and marks them accordingly in the UD MISC field.

    :param Sentence s: The sentence to process
    :param str text: The original text of the sentence, if available
    """
    if not text:
        return

    new_tokens = surface_tokens(s)

    pointer = 0
    for i, token in enumerate(new_tokens):
        # if '-' in token.id:
        #     continue

        token_form = token.form
        pos = text.find(token_form, pointer)
        if pos == -1:
            # The recorded text and the tokens disagree. It happens: some
            # sentences carry editorial marks or a manuscript spelling in the
            # text that were never tokenised. Spacing cannot be read off a
            # text we cannot align, so say so and leave this token alone.
            logger.warning("S%-5s T%-5s- Token '%s' does not occur in the recorded text; "
                           "SpaceAfter cannot be determined", s.id, token.id, token_form)
            continue
        pointer = pos + len(token_form)
        if i == len(new_tokens) - 1:
            token.umisc.pop('SpaceAfter', None)
            continue
        if pointer >= len(text) or text[pointer] != " ":
            token.umisc['SpaceAfter'] = 'No'
        else:
            token.umisc.pop('SpaceAfter', None)
            pointer += 1

def surface_tokens(s: Sentence) -> list[Token]:
    """
    Returns the tokens that make up the surface string of a sentence.

    That is the multiword token itself where there is one, and the ordinary
    token everywhere else -- never both.

    :param Sentence s: The sentence to process
    :return: The surface tokens, in order
    :rtype: List[Token]
    """
    covered: set[str] = set()
    for t in s.tokens:
        if '-' in t.id:
            try:
                start, end = (int(part) for part in t.id.split('-'))
            except ValueError:
                continue
            covered.update(str(n) for n in range(start, end + 1))
    return [t for t in s.tokens if t.id not in covered]


def sync_meta_text(s: Sentence, meta: dict[str, str]) -> None:
    """
    Rebuilds the sentence-level text metadata from the tokens.

    UD requires '# text' to be exactly the FORM column concatenated according
    to SpaceAfter, and the validator rejects the file otherwise. The text that
    ships with MPDT does not always satisfy that: fifteen MPDT_2000 sentences
    carry a folio marker that was never tokenised ('Miedzy któremi 88v łóżek
    ...'), trailing material that was left out of the annotation, or a form
    spelled the way the manuscript has it rather than the way the FORM column
    does. Those are defects in the source metadata, and the published UD
    release silently repaired them by hand.

    Deriving the text from the tokens repairs them by construction. For a
    sentence whose metadata is already consistent this reproduces the original
    string exactly, so it is a no-op for all but the broken ones.

    :param Sentence s: The sentence to process
    :param meta: Metadata dictionary, updated in place
    """
    if not meta:
        return

    tokens = surface_tokens(s)
    if not tokens:
        return

    def rebuild(surface_of: Callable[[Token], str]) -> str:
        out: list[str] = []
        for i, t in enumerate(tokens):
            out.append(surface_of(t))
            if i < len(tokens) - 1 and t.umisc.get('SpaceAfter') != 'No':
                out.append(' ')
        return ''.join(out)

    text = rebuild(lambda t: t.form)
    if 'text' in meta and meta['text'] != text:
        ChangeCollector.record(s.id, '0', f"text metadata rebuilt from the tokens: {meta['text']!r} -> {text!r}",
                               module="postconversion.meta", level='WARNING')
    if 'text' in meta:
        meta['text'] = text
    if 'text_translit' in meta:
        meta['text_translit'] = rebuild(lambda t: t.umisc.get('Translit') or t.form)
