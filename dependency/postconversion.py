"""
Module for handling enhanced Universal Dependencies.

This module provides functions for completing enhanced dependency graphs
according to Universal Dependencies guidelines.
"""
from utils.classes import Sentence, Token
from utils.logger import ChangeCollector

# Relations UD requires to run from the first element of a phrase to the later
# ones, so that a source annotation pointing the other way has to be inverted.
HEAD_INITIAL_RELS = ('conj', 'appos')

# Function words that mark a phrase as a whole rather than one element of it.
# When the front of the phrase moves, these move with it.
PHRASE_MARKERS = ('case', 'mark', 'det', 'cc', 'cc:preconj')

# Parts of speech that head a nominal phrase. UD never lets one of these hold an
# adverbial relation, however adverbially the phrase is being used.
NOMINAL_UPOS = ('NOUN', 'PROPN', 'PRON', 'NUM')

# Nouns that name a quantity, and so can be counted by a numeral written in
# front of them ('sześci kroć sta tysięcy').
QUANTITY_NOUNS = ('sto', 'tysiąc', 'milion', 'miliard')


def postconversion(s: Sentence) -> None:
    """
    Orchestrates the post-conversion process for a sentence.

    This function applies various post-conversion steps to ensure the
    enhanced dependency graph is correctly completed.

    :param Sentence s: The sentence to process
    """
    pronouns_disambiguation(s)
    default_label_conversion(s)
    default_ugov(s)
    unit_fixes(s)
    fix_fixed(s)
    fix_order(s)
    fix_mark(s)
    normalise_punct_labels(s)
    fix_name_mwe(s)

    remove_numtype_adv_kroc(s)
    add_extpos(s)
    delete_punct_children(s)
    delete_cc_children(s)
    complete_eud(s)
    fix_advmod(s)
    delete_mark_children(s)
    ufeats_correction(s)
    eud_correction(s)
    nominalise_obl(s)
    fix_duplicate_core_arguments(s)
    lift_function_word_children(s)
    attach_stray_roots(s)
    close_fixed_gaps(s)
    fix_punct_projectivity(s)
    sync_enhanced_with_basic(s)


def default_ugov(s: Sentence) -> None:
    """
    Sets the gov -> ugov for tokens that don't have a ugov.
    """
    for t in s.tokens:
        if '-' not in t.id:
            if t.ugov_id == '_':
                # If the enhanced governor ID is '_', set it to the basic governor ID
                t.ugov_id = t.gov_id
                ChangeCollector.record(t.sentence.id, t.id, f"Setting gov -> ugov ({t.gov_id}) for token: '{t.form}'", module="postconversion1")


def remove_numtype_adv_kroc(s: Sentence) -> None:
    """
    Removes the 'NumType=Ord' feature from ADV ending in -kroć
    """
    for t in s.tokens:
        if t.upos == 'ADV' and t.lemma.endswith('kroć'):
            t.ufeats.pop('NumType', None)
            ChangeCollector.record(t.sentence.id, t.id, f"Removing 'NumType=Ord' from token: '{t.form}'", module="postconversion2")


def fix_advmod(s: Sentence) -> None:
    """
    Fixes the UPOS of tokens with 'advmod' dependency label UPOS.
    """
    for t in s.tokens:
        if t.udep_label.startswith('advmod') and t.upos in NOMINAL_UPOS:
            # 'ni' is a negative particle that the source tags as a noun. The
            # nominal features go with the nominal reading: an adverb may not
            # carry Case, Gender or Number.
            if t.upos == 'NOUN' and t.lemma == 'ni':
                t.upos = 'ADV'
                t.feats.clear()
                t.ufeats.clear()
            else:
                # UD allows only ADV, ADJ, CCONJ, DET, PART and SYM to hold an
                # advmod. A nominal doing adverbial work -- 'nade wszystko',
                # the ethical dative in 'cóż mi to za...' -- is an oblique,
                # whether or not it comes with a preposition. nominalise_obl
                # runs later and will turn it into nmod if it turns out to
                # modify a nominal rather than a predicate.
                ChangeCollector.record(t.sentence.id, t.id,
                                       f"'{t.udep_label}' -> 'obl' for '{t.form}': "
                                       f"a {t.upos} cannot be an adverbial modifier",
                                       module="postconversion.fix_advmod")
                t.udep_label = 'obl'
        elif t.pos.startswith('inf') and t.next and t.next.lemma == 'by' and t.next.upos == 'AUX' and t.next.gov2 and t.next.gov2.upos == 'NOUN':
            t.next.ugov = t
            t.next.upos = 'SCONJ'
            t.next.udep_label = 'mark'
        elif t.lemma == 'sam' and t.next and t.next.lemma == 'przez' and t.next.next and t.next.next.lemma == 'się':
            t.next.ugov = t
            t.next.udep_label = 'fixed'
            t.next.next.ugov = t
            t.next.next.udep_label = 'fixed'
            t.ufeats['ExtPos'] = 'ADV'


def fix_fixed(s: Sentence) -> None:
    """
    Fixes some 'fixed' dependency labels in a sentence.
    """
    for t in s.tokens:
        if t.children_with_ud_label('fixed'):
            if t.pos.startswith('brev'):
                for child in t.children_with_ud_label('fixed'):
                    child.udep_label = 'flat'
            elif t.pos != 'dig' and any(child.pos.startswith('brev') for child in t.children_with_ud_label('fixed')):
                for child in t.children_with_ud_label('fixed'):
                    if child.pos.startswith('brev'):
                        child.udep_label = 'flat'
            elif t.lemma == 'po' and t.children_with_ud_label('fixed')[0].upos == 'NOUN':
                child = t.children_with_ud_label('fixed')[0]
                if t.gov2 and t.gov2.upos == 'NOUN':
                    child.ugov_id = t.gov2.gov2_id
                    child.udep_label = 'obl'
                    t.ugov_id = child.id
            elif (t.upos == 'X' and t.children_with_ud_label('fixed')[0].upos == 'NOUN'
                  and t.children_with_ud_label('fixed')[0].lemma in QUANTITY_NOUNS and t.ugov):
                # A numeral fragment counting a quantity noun ('sześci kroć sta
                # tysięcy'): the noun is the real head and the fragment counts
                # it. Restricted to quantity nouns on purpose, because the same
                # shape also covers a single word the transcriber split in two
                # ('współ służący'), where neither part counts the other and the
                # multiword unit the conversion already produced is right.
                ugov_id = t.ugov_id
                child = t.children_with_ud_label('fixed')[0]
                t.ugov_id = t.children_with_ud_label('fixed')[0].id
                t.udep_label = 'nummod'
                child.udep_label = 'nmod'
                child.ugov_id = ugov_id
            elif t.lemma == 'ni' and all(t.children_with_ud_label('fixed')[i].lemma in ['w', 'co'] for i in range(len(t.children_with_ud_label('fixed')))):
                c1 = t.children_with_ud_label('fixed')[0] if t.children_with_ud_label('fixed')[0].lemma == 'w' else t.children_with_ud_label('fixed')[1]
                c2 = t.children_with_ud_label('fixed')[1] if t.children_with_ud_label('fixed')[0].lemma == 'w' else t.children_with_ud_label('fixed')[0]
                if t.gov2 and t.gov2.gov2:
                    c1.ugov = c2
                    c1.udep_label = 'case'
                    c2.ugov = t.gov2
                    c2.udep_label = 'obl:arg'
                    t.ugov = t.gov2.gov2
                    t.udep_label = 'advmod:neg'
            elif t.lemma == 'na' and t.children_with_ud_label('fixed')[0].upos == 'NOUN':
                child = t.children_with_ud_label('fixed')[0]
                if t.gov2 and t.udep_label == 'case':
                    child.ugov = t.gov2
                    child.udep_label = 'nmod'
                    t.ugov = child
            elif t.lemma == 'jeżeli' and t.children_with_ud_label('fixed')[0].upos == 'AUX' and t.children_with_ud_label('ccomp'):
                # The clause the ccomp is re-attached to is the xcomp of the
                # grandparent; without it there is nothing to re-attach to.
                grandgov = t.gov2.gov2 if t.gov2 else None
                xcomps = grandgov.children_with_ud_label('xcomp') if grandgov else []
                if grandgov and xcomps:
                    newgov = xcomps[0]
                    t.ugov = grandgov
                    t.udep_label = 'mark'
                    ccomp = t.children_with_ud_label('ccomp')[0]
                    ccomp.ugov = newgov
                    ccomp.udep_label = 'advcl'
            elif t.lemma == 'w' and t.children_with_ud_label('fixed')[0].upos == 'NOUN' and t.ufeats['Case'] == 'Loc' and t.gov2 and t.gov2.gov2 and t.gov2.gov2.children_with_ud_label('amod'):
                child = t.children_with_ud_label('fixed')[0]
                gov = t.gov2
                newgov = gov.gov2.children_with_ud_label('amod')[0]  # type: ignore
                t.ugov = child
                gov.ugov = child
                child.ugov = newgov
                child.udep_label = 'obl'
            # Punctuation can never head a `fixed` expression: the head of a
            # fixed group is its first function word. This turns up in fractions
            # written '1 / 4', where the slash had captured the denominator.
            elif t.upos == 'PUNCT' and t.gov2:
                child = t.children_with_ud_label('fixed')[0]
                t.udep_label = 'punct'
                child.udep_label = 'flat'
                child.ugov = t.gov2
            elif t.pos == 'conj' and t.next and t.next.upos == 'NUM' and t.gov2 and t.gov2.upos == 'NUM':
                gov = t.gov2
                num = t.next
                t.udep_label = 'cc'
                num.ugov = gov
                num.udep_label = 'conj'
            # elif t.lemma == 'milion' and t.children_with_ud_label('fixed')[0].lemma == 'milion':
            #     child = t.children_with_ud_label('fixed')[0]
            #     t.upos = 'NUM'
            #     child.upos = 'NUM'
            #     t.udep_label = 'nummod'
            #     child.udep_label = 'flat'
            #     gov_list = t.children_with_ud_label('nmod:arg')
            #     if gov_list and t.gov2:
            #         gov = gov_list[0]
            #         gov.ugov = t.gov2
            #         t.ugov = gov
            #         gov.udep_label = 'nmod:tmod'
            elif [c for c in t.children2 if c.form.lower() == t.form.lower() and c.udep_label == 'fixed']:
                for c in t.children2:
                    if c.form.lower() == t.form.lower() and c.udep_label == 'fixed' and t.next and t.next.lemma == 'nie' and t.next.gov2 == c:
                        c.udep_label = 'flat'


def fix_mark(s: Sentence) -> None:
    """
    Fixes problems with 'mark'
    """
    for t in s.tokens:
        if t.udep_label == 'mark_rel' and t.lemma == 'co':
            t.upos = 'PART'
            t.ufeats.clear()
        elif t.udep_label == 'mark' and t.upos == 'DET':
            t.udep_label = 'det'


def delete_mark_children(s: Sentence) -> None:
    """
    Deletes children of tokens with 'mark' dependency label.
    """
    for t in s.tokens:
        if t.udep_label == 'mark' and t.children2 and [c for c in t.children2 if c.lemma == 'by']:
            for c in t.children2:
                if c.lemma == 'by' and c.upos == 'AUX':
                    c.upos = 'PART'
        elif t.udep_label == 'mark' and t.uchildren and t.gov2:
            for c in t.uchildren:
                if c.udep_label != 'fixed':
                    c.ugov = t.gov2


def delete_punct_children(s: Sentence) -> None:
    """
    Deletes children of tokens with 'punct' dependency label.
    """
    for t in s.tokens:
        if t.udep_label == 'punct' and t.children2 and t.gov2:
            for c in t.children2:
                if c.upos != 'PUNCT':
                    c.ugov = t.gov2
                    if t.id in c.eud:
                        del c.eud[t.id]


def delete_cc_children(s: Sentence) -> None:
    """
    Deletes children of tokens with 'cc' dependency label.
    """
    for t in s.tokens:
        if t.udep_label == 'cc' and t.children2 and t.gov2:
            for c in t.children2:
                if c.upos not in ['PART', 'CCONJ', 'SCONJ', 'ADV']:
                    c.ugov = t.gov2
                    if t.id in c.eud:
                        del c.eud[t.id]


def fix_order(s: Sentence) -> None:
    """
    Makes conj, appos, fixed and flat chains head-initial.

    UD requires all four to point from the first element to the later ones.
    Where the source has them the other way round, the two nodes swap roles:
    the governor becomes the dependent and inherits the relation, and the
    dependent takes over the governor's own attachment.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if t.udep_label in HEAD_INITIAL_RELS and t.gov2 and int(t.gov2.id) > int(t.id):
            relation = t.udep_label
            # Hold on to the governor. The swap below repoints t at its
            # grandparent, so re-reading t.gov2 afterwards yields the wrong
            # node -- and matches t itself, which used to attach t to t.
            gov = t.gov2
            old_label = gov.udep_label
            old_gov = gov.gov2_id
            gov.udep_label = relation
            gov.ugov = t
            gov.eud.clear()
            t.ugov_id = old_gov
            t.udep_label = old_label
            for t2 in s.tokens:
                if t2 is t or t2 is gov:
                    continue
                if t2.gov2 and t2.gov2.id == gov.id:
                    # The rest of the chain now hangs off the new head.
                    if t2.udep_label == relation:
                        t2.ugov = t
                    # So do the function words that mark the phrase as a whole:
                    # they precede it, and the front of the phrase has moved.
                    elif t2.udep_label in PHRASE_MARKERS and int(t2.id) < int(t.id):
                        t2.ugov = t
                if t2.eud and gov.id in t2.eud and t2.eud[gov.id] == relation:
                    del t2.eud[gov.id]
                    t2.eud = {t.id: relation}
        if t.udep_label in ['fixed', 'flat'] and t.gov2 and int(t.gov2.id) > int(t.id):
            gov = t.gov2
            old_label = gov.udep_label
            old_gov = gov.gov2_id
            gov.udep_label = t.udep_label
            gov.ugov = t
            t.ugov_id = old_gov
            t.udep_label = old_label
            # The enhanced dependencies belong to whichever node holds the
            # external attachment, which after the swap is t.
            t.eud = gov.eud.copy() if gov.eud else {}
            gov.eud.clear()


def normalise_punct_labels(s: Sentence) -> None:
    """
    Forces every PUNCT token to carry the 'punct' relation.

    UD requires punctuation to bear exactly this relation. A handful of MPDT
    tokens reach this point with a relation inherited from a restructuring step
    (e.g. a comma promoted along with the conjunct it was attached to).

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if t.upos == 'PUNCT' and t.udep_label != 'punct':
            ChangeCollector.record(
                s.id, t.id,
                f"Forcing 'punct' relation on PUNCT token: '{t.form}' (was '{t.udep_label}')",
                module="postconversion")
            t.udep_label = 'punct'


# Honorific nouns that combine with a possessive pronoun to form a title:
# 'Jego Mć', 'Ich Mciom', 'z Ich Mściami' (= 'His/Their Grace').
HONORIFIC_LEMMAS = {'mć', 'mść'}


def fix_name_mwe(s: Sentence) -> None:
    """
    Relabels 'mwe' inside a name-like unit as 'flat' rather than 'fixed'.

    UD reserves 'fixed' for grammaticalised function-word expressions and uses
    'flat' for headless sequences such as names and titles. MPDT tags both with
    'mwe', so the distinction has to be recovered here. A unit counts as
    name-like when it is an honorific title, when it sits inside a named entity
    ('ne' in the source annotation), or when both members are unrecognised
    tokens ('ign'), which in practice means a proper name the analyser missed.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if t.udep_label != 'fixed' or t.dep_label != 'mwe':
            continue
        gov = t.gov
        name_like = (
            t.lemma in HONORIFIC_LEMMAS
            or (gov is not None and gov.lemma in HONORIFIC_LEMMAS)
            or (gov is not None and gov.dep_label == 'ne')
            or (t.pos == 'ign' and gov is not None and gov.pos == 'ign')
        )
        if name_like:
            ChangeCollector.record(
                s.id, t.id,
                f"Relabelling 'mwe' as 'flat' in a name-like unit: '{t.form}'",
                module="postconversion")
            t.udep_label = 'flat'


def stray_root_label(t: Token) -> str:
    """
    Chooses the relation by which a leftover root joins the real one.

    :param Token t: The leftover root
    :return: 'punct', 'conj' or 'parataxis'
    :rtype: str
    """
    if t.upos == 'PUNCT':
        return 'punct'
    # The source labelled it a conjunct, or it carries the conjunction itself:
    # either way the two clauses are coordinated. Where nothing says so, UD
    # asks for 'parataxis', which is the relation for clauses juxtaposed
    # without any word to say how they go together.
    if t.dep_label == 'conjunct' or t.children_with_ud_label('cc'):
        return 'conj'
    return 'parataxis'


def attach_stray_roots(s: Sentence) -> None:
    """
    Leaves the sentence with exactly one root, labelled 'root'.

    A sentence has one root and UD admits no exception. More than one survives
    the conversion when the source hangs several clauses on a coordinating
    conjunction and labels the first of them something other than a conjunct,
    so that the coordination pass cannot tell which clause is to become the
    head and leaves them all attached to the conjunction, which is itself the
    root and is then lifted away as a 'cc'.

    Whatever the cause, the repair is the same: the first root keeps the
    sentence and the others join it. The relation the source gave the first
    one describes its place in a structure that no longer exists, so it is
    replaced by 'root', which is the only relation a root may hold.

    :param Sentence s: The sentence to process
    """
    roots = sorted((t for t in s.tokens if '-' not in t.id and t.gov2_id == '0'),
                   key=lambda t: int(t.id))
    if len(roots) < 2:
        return
    head = roots[0]
    for t in roots[1:]:
        label = stray_root_label(t)
        ChangeCollector.record(
            s.id, t.id,
            f"'{t.form}' was left as a second root of the sentence, so it is "
            f"attached to '{head.form}' as '{label}'",
            module="postconversion.stray_roots")
        t.ugov = head
        t.gov = head
        t.udep_label = label
        t.eud.clear()
        t.eud = {head.id: label}
    head.udep_label = 'root'
    head.eud.clear()
    head.eud = {'0': 'root'}


def add_extpos(s: Sentence) -> None:
    """
    Adds external part-of-speech tags to the adequate tokens in a sentence,
    and for each token with a 'fixed' child, writes a 3-line report entry
    into extpos_report.txt.

    Report format per fixed-child:
      Sentence <sent_id> Tokens <parent_id>, <fixed_child_id>
      <sentence text>
      <parent.form> <parent.upos>, <child.form> <child.upos>, <parent.ufeats['ExtPos']>

    :param Sentence s: The sentence to process
    """
    # open once per sentence
    for t in s.tokens:
        fixed_children = t.children_with_ud_label('fixed')
        if not fixed_children:
            continue

        # set the ExtPos feature
        t.ufeats = {'ExtPos': extpos(t, t.children_with_ud_label('fixed'))}


def extpos(t: Token, ch: list[Token]) -> str:
    """
    Determines the external part-of-speech tag for a token and child(ren).

    :param Token token: The token to analyze
    :param list[Token] fixed_children: The fixed children of the token
    :return: The external part-of-speech tag
    :rtype: str
    """
    # if len(ch) > 1:
    #     print(f'LOL {t.sentence.id} {t.form} {[c.form for c in ch]}')
    c = ch[0]
    if t.lemma == 'dla' and c.form == 'tego':
        return 'ADV'
    if t.lemma in ['wraz', 'razem'] and c.lemma in ['z', 'ze']:
        return 'ADP'
    if t.upos == 'ADP' and t.udep_label.startswith('advmod'):
        return 'ADV'
    if c.lemma == 'i':
        if t.lemma == 'jako' and t.upos == 'CCONJ':
            t.upos = 'SCONJ'
            return 'SCONJ'
        return 'CCONJ'
    if t.upos == 'DET' and t.ufeats['Case'] == 'Ins' and c.upos == 'NOUN':
        return 'ADV'
    if t.upos == 'PART' and c.upos == 'ADV':
        return 'ADV'
    if t.lemma == 'to' and t.upos == 'PART' and c.lemma == 'być' and c.upos == 'VERB' and t.udep_label == 'advmod:emph':
        return 'CCONJ'
    if t.lemma == 'za' and c.form == 'czym':
        return 'SCONJ'
    if t.lemma == 'a' and c.lemma in ['mianowicie', 'niżeli']:
        return 'CCONJ'
    if t.lemma == 'jednak' and c.lemma == 'że':
        return 'CCONJ'
    if t.upos in ['DET', 'PRON', 'NOUN'] and c.upos in ['DET', 'PRON', 'NOUN'] and t.form.istitle() and c.form.istitle():
        return 'PROPN'
    if t.lemma == 'gdy' and c.lemma == 'by':
        return 'SCONJ'
    if t.lemma == 'czy' and c.lemma == 'to':
        return 'SCONJ'
    if t.lemma == 'jako' and c.lemma == 'to' and t.udep_label.startswith('adv'):
        return 'ADV'
    if t.lemma == 'jako' and t.upos in ['ADP', 'PART'] and c.lemma == 'to' and c.upos == 'PART':
        return 'SCONJ'
    if t.lemma == 'sam' and c.lemma == 'przez' and ch[1].lemma == 'się':
        return 'ADV'
    if t.lemma == 'co' and c.lemma == 'do':
        return 'ADP'
    if t.lemma == 'jednak' and t.upos == 'PART' and c.lemma == 'ż' and c.upos == 'PART':
        return 'CCONJ'
    if t.lemma == 'nie' and c.lemma == 'tylko':
        return 'CCONJ'
    if t.lemma == 'czy' and c.lemma == 'li' and c.next and c.next.lemma == 'ż':
        return 'ADV'
    if t.lemma == 'i' and c.upos == 'PART' and t.udep_label == 'advmod:emph':
        return 'ADV'
    if t.lemma == 'co' and c.lemma == 'za':
        return 'ADV'
    if t.lemma == 'a' and c.lemma in ['zatym', 'zatem']:
        return 'ADV'
    if t.upos == 'X':
        return c.upos
    return t.upos


def unit_fixes(s: Sentence) -> None:
    """
    Fixes certain issues in the dependency graph for a sentence.
    """
    for t in s.tokens:
        if t.lemma == 'jako' and t.children_with_lemma('ż') and t.dep_label == 'adjunct_caus':
            ze = t.children_with_lemma('ż')[0]
            ze.udep_label = 'fixed'
            shead = t.children_with_ud_label('ccomp')[0]
            gov = t.ugov
            shead.ugov = gov  # type: ignore
            shead.udep_label = 'advcl'
            t.ugov = shead
            t.udep_label = 'mark'
            t.eud.clear()
        elif t.lemma == 'jako' and t.children_with_ud_label('xcomp:pred') and t.gov and t.gov.upos == 'VERB':
            xcomp = t.children_with_ud_label('xcomp:pred')[0]
            xcomp.udep_label = 'obl'
            xcomp.ugov_id = t.gov2_id
            xcomp.eud.clear()
            t.ugov = xcomp
            t.udep_label = 'case'
            t.upos = 'ADP'
            t.eud.clear()
        elif t.lemma == 'niech' and t.ugov and t.ugov.children_with_lemma('ż'):
            for child in t.ugov.children_with_lemma('ż'):
                child.ugov = t
                child.udep_label = 'fixed'
        elif t.form in ['ż', 'ć'] and t.gov2 and t.udep_label == 'fixed' and t.upos == 'PART':
            t.udep_label = 'advmod:emph'
        elif t.upos == 'ADV' and 'NumType' in t.ufeats:
            t.ufeats.pop('NumType', None)

def ufeats_correction(s: Sentence) -> None:
    """
    Corrects the ufeats dictionary for each token in the sentence.
    """
    for t in s.tokens:
        if 'Case' in t.ufeats and t.ufeats['Case'] == '':
            # If the Case feature is empty, remove it
            del t.ufeats['Case']
            ChangeCollector.record(t.sentence.id, t.id, f"Removed empty 'Case' feature for token: '{t.form}'", module="postconversion")


def complete_eud(s: Sentence) -> None:
    """
    Completes the enhanced dependency graph for a sentence.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if '-' not in t.id:
            # Handle special cases for mark_rel
            if t.udep_label == 'mark_rel':
                ChangeCollector.record(t.sentence.id, t.id, f"Converting mark_rel to mark for token: '{t.form}'", module="postconversion")
                t.udep_label = 'mark'
                if t.ugov and t.ugov.gov_id != '0':
                    t.eud = {t.ugov.gov_id: 'ref'}

            # Add the basic dependency to the enhanced dependencies
            t.eud = {t.ugov_id: t.udep_label}

        # Update any placeholder governors in the enhanced-deps map
        for gov in list(t.data['eud'].keys()):
            label = t.data['eud'][gov]
            if gov.startswith('gov_'):
                # Log the replacement
                ChangeCollector.record(
                    t.sentence.id,
                    t.id,
                    f"Converting placeholder governor '{gov}' for token: '{t.form}'",
                    module="postconversion"
                )
                # Figure out the real ID to use
                tok = s.dict_by_id.get(gov.split('_', 1)[1])
                if tok:
                    real_id = tok.gov2_id  # this is either tok.ugov_id or tok.gov_id
                else:
                    # fallback: strip the "gov_" prefix
                    real_id = gov.split('_', 1)[1]

                # remove the placeholder and insert under the real ID
                del t.data['eud'][gov]
                if real_id != '0':
                    t.eud = {real_id: label}
            elif t.data['eud'][gov] == 'mark_rel':
                t.data['eud'][gov] = 'mark'

        # Convert any “_” labels to the true UD label without clobbering other entries
        for gov, lab in list(t.data['eud'].items()):
            if lab == '_' and t.ugov:
                ChangeCollector.record(
                    t.sentence.id,
                    t.id,
                    f"Converting placeholder label '_' to '{t.ugov.udep_label}' for token: '{t.form}'",
                    module="postconversion"
                )
                t.data['eud'][gov] = t.ugov.udep_label


def eud_correction(s: Sentence) -> None:
    """
    Converts conjunct dependencies to enhanced dependencies.

    This function processes each token in the sentence and converts
    conjunct dependencies to enhanced dependencies according to the
    Universal Dependencies guidelines.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if t.udep_label == 'conj':
            # Reset enhanced dependencies to those of the governor, then add 'conj'
            deps = t.data['eud']
            deps.clear()
            for gov_key, gov_label in t.gov2.data['eud'].items():  # type: ignore
                # An inherited edge that points back at this very token would be
                # a self-loop, which the format forbids.
                if gov_label != 'root' and gov_key != t.id:
                    t.eud = {gov_key: gov_label}
            t.eud = {t.gov2_id: 'conj'}  # set the conjunct label
        # if t.gov_id != 0 and there are any 'root' relations in eud, remove  them
        if t.gov2_id != '0' and any(label == 'root' for label in t.data['eud'].values()):
            for gov in list(t.data['eud'].keys()):
                if t.data['eud'][gov] == 'root':
                    del t.data['eud'][gov]
        # Belt and braces: no enhanced edge may be its own head.
        if t.id in t.data['eud']:
            del t.data['eud'][t.id]


def default_label_conversion(s: Sentence) -> None:
    """
    Applies default label conversions for any remaining unconverted labels.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if t.udep_label == '_' and '-' not in t.id:
            if t.dep_label == 'conjunct':
                t.udep_label = 'case' if t.upos == 'ADP' else 'conj'
                ChangeCollector.record(t.sentence.id, t.id, f"Converting conjunct label to '{t.udep_label}' for token: '{t.form}'", module="postconversion")
            else:
                t.udep_label = 'dep'


def pronouns_disambiguation(s: Sentence) -> None:
    """
    Disambiguates pronouns in the sentence.

    This function modifies the ufeats dictionary to distinguish between
    interrogative and relative pronouns based on their syntactic context.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if 'PronType' in t.ufeats and t.ufeats['PronType'] == 'Int,Rel':
            visited: set[str] = set()
            pronoun_type = look_for_clause_type(t, visited)
            if pronoun_type == 'Rel':
                t.ufeats['PronType'] = 'Rel'
            elif pronoun_type == 'Int':
                t.ufeats['PronType'] = 'Int'
            # A pronoun swallowed by a grammaticalised expression -- the 'czym'
            # of 'za czym', the 'czego' of 'dla czego' -- is neither one nor
            # the other, and the two readings really do both occur: 'dla czego'
            # heads a question in one sentence and resumes the previous clause
            # in the next. The value was deleted here, which left a PRON with
            # no PronType at all and is not something UD allows. Leave the
            # underspecified 'Int,Rel' in place instead; it says exactly what
            # is known.


def look_for_clause_type(t: Token | None, visited: set[str]) -> str:
    """
    Determines the clause type for a pronoun based on its syntactic context.

    This function recursively examines the dependency path to determine
    whether a pronoun is used in a relative clause, an interrogative clause,
    a multiword expression, or as a root.

    :param Token t: The pronoun token
    :return: The clause type ('Rel', 'Int', 'Mwe', or '')
    :rtype: str
    """
    if isinstance(t, Token):
        # If we've already visited this token, we have a cycle
        if t.id in visited:
            ChangeCollector.record(t.sentence.id, t.id, f"Cycle detected in pronoun resolution for token '{t.form}'", module="postconversion", level='WARNING')
            return ''

        visited.add(t.id)

        if t.gov2_id:
            if t.udep_label == 'acl:relcl':
                return 'Rel'
            elif t.udep_label.startswith('ccomp') or t.udep_label.startswith('xcomp') or t.udep_label.startswith('advcl') or t.udep_label == 'root':
                return 'Int'
            elif t.udep_label == 'fixed':
                return 'Mwe'
            else:
                # print(t.to_string(form='mpdt'), t.to_string(form='ud'))
                return look_for_clause_type(t.gov2, visited)
        else:
            ChangeCollector.record(t.sentence.id, t.id, f"No governor found for pronoun: '{t.form}'", module="postconversion", level='WARNING')
            return ''
    return ''

# An oblique relation and the nominal-modifier relation that replaces it when
# the governor turns out not to be a predicate. Polish does not license
# nmod:agent, so obl:agent collapses to plain nmod.
OBL_TO_NMOD = {
    'obl': 'nmod',
    'obl:arg': 'nmod:arg',
    'obl:cmp': 'nmod:cmp',
    'obl:agent': 'nmod',
}

# Relations that can only hold of a nominal, never of a clause.
NOMINAL_ONLY_RELS = {'nsubj', 'obj', 'iobj', 'obl', 'vocative', 'dislocated', 'expl', 'nmod'}

# A governor bearing one of these dependents is a predicate after all.
CLAUSE_INDICATORS = {'cop', 'nsubj', 'csubj'}


def is_plain_nominal(t: Token | None) -> bool:
    """
    Reports whether a token is a nominal that cannot be the head of a clause.

    The test mirrors the one the UD validator applies, deliberately: the token
    is a NOUN, PROPN or PRON; it holds a relation that only a nominal can hold;
    and it has no copula or subject of its own, which would make it the head of
    a clause and so a legitimate predicate. Anything less certain counts as a
    possible predicate and is left alone.

    :param Token t: The token to test, or None
    :return: True if the token can only be a nominal
    :rtype: bool
    """
    if not t or t.upos not in ('NOUN', 'PROPN', 'PRON'):
        return False
    if t.udep_label.split(':')[0] not in NOMINAL_ONLY_RELS:
        return False
    return not any(c.udep_label.split(':')[0] in CLAUSE_INDICATORS for c in t.uchildren)


def nominalise_obl(s: Sentence) -> None:
    """
    Retypes oblique dependents of plain nominals as nominal modifiers.

    UD reserves obl for dependents of a predicate; a dependent of a nominal is
    nmod. MPDT generates obl from the source adjunct labels without looking at
    what the governor is, so a deverbal noun that is itself an argument of
    something else ('po wyszciu Grzegorza', 'w ograniczeniu za prawem wiecznym')
    keeps collecting obliques it cannot license.

    Both layers are treated the same way. Doing only the basic layer would leave
    an enhanced obl edge that the basic layer has already rejected, which is how
    a conjunct of a retyped token ends up disagreeing with it.

    This is the largest single class of validator errors in MPDT, and one the
    published UD release does not address.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if '-' in t.id:
            continue
        new_label = OBL_TO_NMOD.get(t.udep_label)
        if new_label and is_plain_nominal(t.gov2):
            ChangeCollector.record(t.sentence.id, t.id,
                                   f"'{t.udep_label}' -> '{new_label}' for '{t.form}': its governor "
                                   f"'{t.gov2.form}' is a nominal, not a predicate",  # type: ignore
                                   module="postconversion.nominalise_obl")
            t.udep_label = new_label

    # Second pass, so the enhanced graph is judged against settled relations.
    for t in s.tokens:
        if '-' in t.id:
            continue
        for head_id, label in list(t.eud.items()):
            enhanced_label = OBL_TO_NMOD.get(label)
            if enhanced_label and is_plain_nominal(s.dict_by_id.get(head_id)):
                t.eud = {head_id: enhanced_label}


def fix_punct_projectivity(s: Sentence) -> None:
    """
    Re-attaches punctuation whose arc crosses another one.

    UD asks two things of a punctuation arc. It must be projective itself:
    everything between the mark and its head has to sit inside that head's
    subtree. And it must not be the reason some other word's arc is
    non-projective: a mark sitting in the gap of a long arc is blamed for that
    gap unless its own head is in the gap too.

    Both are the same property looked at from two sides, and both are decided
    purely by where the mark is attached, so the repair is to look for a better
    head. The candidates are the ones that leave the mark in the same part of
    the tree -- the chain of ancestors above the current head, then the current
    head's own subtree, nearest first -- and the first that satisfies both
    conditions wins. A mark that already satisfies them is never touched, so
    this cannot disturb a well-formed tree, and a mark with no good head at all
    is left where the conversion put it rather than moved somewhere arbitrary.

    The two tests are deliberate transcriptions of the validator's own, down to
    the exemptions: non-projectivity inherited from an ancestor is that
    ancestor's fault, not the mark's.

    :param Sentence s: The sentence to process
    """
    tokens = [t for t in s.tokens if '-' not in t.id]
    if not tokens:
        return
    ids = [int(t.id) for t in tokens]
    maxid = max(ids)

    def parents(mark: Token, head: Token) -> dict[int, int]:
        """The governor of every word, with the mark hypothetically under head."""
        table = {}
        for t in tokens:
            gov = head if t is mark else t.gov2
            table[int(t.id)] = int(gov.id) if gov else 0
        return table

    def ancestors_of(node: int, table: dict[int, int]) -> set[int]:
        """Every governor above a word, the root included, cycles tolerated."""
        chain = {0}
        while node and node not in chain:
            chain.add(node)
            node = table.get(node, 0)
        return chain

    def dominates(head: int, node: int, table: dict[int, int]) -> bool:
        return head in ancestors_of(node, table)

    def is_nonprojective(mark: int, head: int, table: dict[int, int]) -> bool:
        """Whether anything between the mark and its head sits outside it."""
        lo, hi = sorted((mark, head))
        return any(not dominates(head, i, table) for i in ids if lo < i < hi)

    def causes_nonprojectivity(mark: int, head: int, table: dict[int, int]) -> bool:
        """Whether the mark is the word to blame for some other arc's gap."""
        above = ancestors_of(head, table)
        if head < mark:
            left_range, right_range = range(head + 1, mark), range(mark + 1, maxid + 1)
        else:
            left_range, right_range = range(1, mark), range(mark + 1, head)
        for i in ids:
            gov = table.get(i, 0)
            if gov in above:
                # The gap is the ancestor's doing, not the mark's.
                continue
            if i in left_range and gov > mark and (head < mark or gov < head):
                return True
            if i in right_range and gov < mark and (head > mark or gov > head):
                return True
        return False

    def is_clean(mark: Token, head: Token) -> bool:
        table = parents(mark, head)
        m, h = int(mark.id), int(head.id)
        return not is_nonprojective(m, h, table) and not causes_nonprojectivity(m, h, table)

    def candidates(mark: Token, head: Token) -> list[Token]:
        """Ancestors of the current head, then its subtree, then the rest.

        The first two groups keep the mark inside the branch the conversion
        put it in, which is where the right head almost always is. But a mark
        can also land in a branch that has no room for it at all -- a slash
        between two coordinated clauses that was hung on the second clause,
        say -- and then nothing above or below the current head is clean. So
        the remaining words follow, nearest to the mark first, which for
        punctuation is the usual reading: a mark belongs to the phrase it
        stands next to.
        """
        # `Token.ugov` answers with a freshly built pseudo-root when the head is
        # the sentence root, so the walk has to stop short of it: attaching a
        # mark there would write head 0 and give the sentence a second root.
        upward, node, seen = [], head.gov2, {head.id}
        while node and node.id not in seen and node.id != '0':
            upward.append(node)
            seen.add(node.id)
            node = node.gov2
        downward, frontier = [], [head]
        while frontier:
            frontier = [c for t in frontier for c in t.uchildren if c.upos != 'PUNCT']
            downward.extend(frontier)
        near = sorted((t for t in tokens
                       if t.upos != 'PUNCT' and t.id not in seen | {c.id for c in downward}),
                      key=lambda t: (abs(int(t.id) - int(mark.id)), int(t.id)))
        return upward + downward + near

    for mark in tokens:
        if mark.upos != 'PUNCT' or mark.udep_label != 'punct':
            continue
        head = mark.gov2
        if not head or is_clean(mark, head):
            continue

        for candidate in candidates(mark, head):
            if candidate is mark or not is_clean(mark, candidate):
                continue
            ChangeCollector.record(mark.sentence.id, mark.id,
                                   f"'{mark.form}' moved from '{head.form}' ({head.id}) to "
                                   f"'{candidate.form}' ({candidate.id}): the original arc "
                                   f"crossed another one",
                                   module="postconversion.fix_punct_projectivity")
            mark.ugov = candidate
            mark.data['eud'].clear()
            mark.eud = {candidate.id: 'punct'}
            break


# What UD lets a function word keep as a dependent, by the universal part of the
# function word's own relation. The lists are taken from the validator's leaf
# tests so that this pass fires exactly where the validator would object, and
# nowhere else. 'goeswith' is deliberately absent: it may keep nothing at all.
FUNCTION_WORD_CHILDREN = {
    'case': ('advmod', 'obl', 'goeswith', 'fixed', 'reparandum', 'conj', 'cc', 'punct'),
    'mark': ('advmod', 'obl', 'goeswith', 'fixed', 'reparandum', 'conj', 'cc', 'punct'),
    'aux': ('goeswith', 'fixed', 'reparandum', 'conj', 'cc', 'punct'),
    'cop': ('goeswith', 'fixed', 'reparandum', 'conj', 'cc', 'punct'),
    'clf': ('advmod', 'obl', 'goeswith', 'fixed', 'reparandum', 'conj', 'cc', 'punct'),
    'det': ('det', 'case', 'advmod', 'obl', 'clf', 'goeswith', 'fixed', 'flat',
            'compound', 'reparandum', 'discourse', 'parataxis', 'conj', 'cc', 'punct'),
    'cc': ('goeswith', 'fixed', 'reparandum', 'conj', 'punct'),
    'fixed': ('goeswith', 'reparandum', 'conj', 'punct'),
    'goeswith': (),
    'punct': ('punct',),
}

# A possessive determiner is referential, so it may head the things a referent
# can head. The validator relaxes the 'det' test for exactly these.
POSSESSIVE_DET_CHILDREN = ('appos', 'acl', 'nmod')


def lift_function_word_children(s: Sentence) -> None:
    """
    Re-attaches dependents that a function word is not allowed to keep.

    UD treats case markers, markers, auxiliaries, copulas, determiners,
    coordinating conjunctions and the members of a fixed expression as leaves,
    give or take a short list of tolerated modifiers. The source treebank has no
    such constraint: it hangs a relative clause off a demonstrative, or lets a
    'mwe' chain run from each element to the previous one rather than all to the
    first. Converting those structures one relation at a time preserves the
    shape, and the shape is what UD rejects.

    The repair is uniform and conservative. A dependent the governing function
    word may not keep is moved one step up, to that function word's own
    governor, which is the content word the whole phrase belongs to; its label
    is untouched, because the label describes the dependent, not the attachment.
    Moving a 'flat' or 'fixed' member up is how a chain becomes the flat,
    head-initial structure UD asks for, and repeating the pass to a fixed point
    unwinds chains of any length.

    :param Sentence s: The sentence to process
    """
    for _ in range(len(s.tokens) + 1):
        moved = False
        for t in s.tokens:
            if '-' in t.id:
                continue
            allowed = FUNCTION_WORD_CHILDREN.get(t.udep_label.split(':')[0])
            if allowed is None or not t.gov2:
                continue
            for child in list(t.uchildren):
                label = child.udep_label.split(':')[0]
                if label in allowed:
                    continue
                # Negation may modify any function word, by explicit guideline.
                if (t.udep_label != 'punct' and label == 'advmod'
                        and child.upos in ('PART', 'ADV')
                        and child.ufeats.get('Polarity') == 'Neg'):
                    continue
                # A possessive determiner is referential and keeps more.
                if (t.udep_label.split(':')[0] == 'det'
                        and t.ufeats.get('Poss') == 'Yes'
                        and label in POSSESSIVE_DET_CHILDREN):
                    continue
                ChangeCollector.record(child.sentence.id, child.id,
                                       f"'{child.form}' ({child.udep_label}) moved from "
                                       f"'{t.form}' ({t.id}) to '{t.gov2.form}' ({t.gov2.id}): "
                                       f"a '{t.udep_label}' may not have a "
                                       f"'{child.udep_label}' dependent",
                                       module="postconversion.lift_function_word_children")
                if t.id in child.data['eud']:
                    inherited = child.data['eud'].pop(t.id)
                    child.eud = {t.gov2.id: inherited}
                child.ugov = t.gov2
                moved = True
        if not moved:
            return


# Relations UD allows a predicate only one of. The validator groups them exactly
# this way: a subject is a subject whether it is nominal or clausal.
CORE_ARGUMENT_GROUPS = (('nsubj', 'csubj'), ('obj',), ('iobj',))

# Markers that show a dependent is the later member of a coordination.
COORDINATORS = ('cc', 'cc:preconj')


# Features two words must share before they can be read as one nominal phrase.
AGREEMENT_FEATURES = ('Case', 'Number', 'Gender')

# What may stand between the two without breaking the phrase up: clitics,
# particles and punctuation carry no phrase of their own.
PHRASE_INTERNAL_UPOS = ('PART', 'PUNCT')


def agrees_as_determiner(first: Token, second: Token, s: Sentence) -> bool:
    """
    Reports whether two words are a determiner and its noun written apart.

    'to wszytko wyznawam' -- all this I confess -- has both words tagged as
    nouns and both attached to the verb as objects, because the source marks
    grammatical function and does not have to choose a head inside the phrase.
    UD does: one of them heads the phrase and the other determines it.

    The evidence required is deliberately strict, because the alternative
    reading -- two genuinely separate arguments -- is the one the source
    asserts. The two words must agree in case, number and gender; the first
    must be a pronoun, which is what a determiner looks like before it is
    retagged; and nothing may stand between them except clitics and
    punctuation, which belong to no phrase of their own.

    :param Token first: The earlier of the two
    :param Token second: The later of the two
    :param Sentence s: The sentence they belong to
    :return: True if the pair is one phrase
    :rtype: bool
    """
    if first.upos not in ('PRON', 'DET'):
        return False
    for feature in AGREEMENT_FEATURES:
        value = first.ufeats.get(feature)
        if not value or value != second.ufeats.get(feature):
            return False
    lo, hi = int(first.id), int(second.id)
    return all(t.upos in PHRASE_INTERNAL_UPOS
               for t in s.tokens if '-' not in t.id and lo < int(t.id) < hi)


def fix_duplicate_core_arguments(s: Sentence) -> None:
    """
    Resolves a predicate that has ended up with two of the same core argument.

    UD lets a predicate have one subject and one direct object, and the
    validator enforces it. Two sources of duplicates survive the conversion.

    The first is a coordination the annotator left half-attached: 'pobrał
    białychgłów ... i niewinnych dziatek' has both nouns hanging off the verb as
    objects, with the conjunction attached to the second one rather than joining
    the two. The conjunction is the giveaway, and the repair is the obvious one
    -- the second noun is a conjunct of the first, and inherits its place in the
    enhanced graph the way every other conjunct does.

    The second is a predicative clause nested inside another: 'Co by była za
    przyczyna ... jest to rzecz tak trudna', where the subject of the outer
    clause lands on the predicate of the inner one. UD's device for that is the
    :outer subtype, which is what the validator asks for by name, and which
    Polish licenses for nsubj.

    Anything else is left alone: a duplicate with neither a conjunction nor a
    reading as an outer subject is a disagreement about the analysis, not a
    mechanical slip, and guessing would only hide it.

    :param Sentence s: The sentence to process
    """
    for head in s.tokens:
        if '-' in head.id:
            continue
        for group in CORE_ARGUMENT_GROUPS:
            members = sorted((c for c in head.uchildren
                              if c.udep_label.split(':')[0] in group
                              and not c.udep_label.endswith(':outer')),
                             key=lambda c: int(c.id))
            if len(members) < 2:
                continue
            first = members[0]
            for other in members[1:]:
                if any(c.udep_label in COORDINATORS for c in other.uchildren):
                    ChangeCollector.record(other.sentence.id, other.id,
                                           f"'{other.form}' ({other.udep_label}) made a conjunct "
                                           f"of '{first.form}' ({first.id}): a predicate cannot "
                                           f"have two '{group[0]}' dependents, and this one "
                                           f"carries the conjunction",
                                           module="postconversion.fix_duplicate_core_arguments")
                    other.data['eud'].clear()
                    for gov_id, label in first.data['eud'].items():
                        if label != 'root' and gov_id != other.id:
                            other.eud = {gov_id: label}
                    other.eud = {first.id: 'conj'}
                    other.ugov = first
                    other.udep_label = 'conj'
                elif agrees_as_determiner(first, other, s):
                    ChangeCollector.record(first.sentence.id, first.id,
                                           f"'{first.form}' made the determiner of "
                                           f"'{other.form}' ({other.id}): they agree and stand "
                                           f"together, so they are one phrase rather than two "
                                           f"'{group[0]}' dependents",
                                           module="postconversion.fix_duplicate_core_arguments")
                    first.data['eud'].clear()
                    first.eud = {other.id: 'det'}
                    first.ugov = other
                    first.udep_label = 'det'
                    first.upos = 'DET'
                elif first.udep_label == 'nsubj':
                    # UD subtypes the subject of the OUTER clause and leaves the
                    # inner one plain -- "the innermost nested clause is the
                    # 'normal' clause". The outer clause encloses the inner, so
                    # its subject precedes the inner subject in every instance
                    # attested here. Only nsubj:outer is licensed for Polish, so
                    # a clausal outer subject is left alone rather than mislabelled.
                    ChangeCollector.record(first.sentence.id, first.id,
                                           f"'{first.form}' subtyped ':outer': it is the subject "
                                           f"of the clause that encloses the one built around "
                                           f"'{head.form}', whose own subject is '{other.form}'",
                                           module="postconversion.fix_duplicate_core_arguments")
                    if head.id in first.data['eud'] and first.data['eud'][head.id] == 'nsubj':
                        first.data['eud'][head.id] = 'nsubj:outer'
                    first.udep_label = 'nsubj:outer'
                    break


def sync_enhanced_with_basic(s: Sentence) -> None:
    """
    Makes the enhanced graph agree with the tree it was built from.

    The enhanced edge of a word is written early, by ``complete_eud``, and
    several later passes then move words about: an emphatic particle is
    raised to the word it modifies, a case marker follows its noun, a
    subject is re-pointed when a copula clause is restructured. None of them
    rewrote the enhanced edge, so the word ended up with a basic head and an
    enhanced head that named different words -- a reading of the sentence
    that nothing in the conversion actually intends. The published release
    has nineteen such words; the source releases have between six and
    sixteen each.

    The enhanced graph is allowed to differ from the tree, but only for a
    reason: a conjunct inherits its governor's edges, a relative pronoun
    gains a 'ref' edge. Those words keep their basic head in the enhanced
    set as well, so they are left alone here. What is repaired is the word
    whose enhanced edge is simply the stale copy of an edge that has since
    moved: the one edge is redirected rather than a second one added, so no
    word gains a head it never had.

    :param Sentence s: The sentence to process
    """
    for t in s.tokens:
        if '-' in t.id:
            continue
        head, label = t.gov2_id, t.udep_label
        if not head or not label:
            continue
        edges = t.data['eud']
        if head in edges:
            continue

        stale = [gov for gov, lab in edges.items() if lab == label]
        if len(edges) == 1:
            outdated = next(iter(edges))
        elif len(stale) == 1:
            outdated = stale[0]
        else:
            # Several edges and none of them is recognisably the basic one.
            # Adding the basic edge is still right; leave the rest in place.
            outdated = None

        if outdated is not None:
            ChangeCollector.record(t.sentence.id, t.id,
                                   f"'{t.form}' enhanced head moved from {outdated} to {head}: "
                                   f"the basic head had changed since",
                                   module="postconversion.sync_enhanced_with_basic")
            del edges[outdated]
        else:
            ChangeCollector.record(t.sentence.id, t.id,
                                   f"'{t.form}' given the enhanced edge {head}:{label} to match "
                                   f"its basic head",
                                   module="postconversion.sync_enhanced_with_basic")
        t.eud = {head: label}


def close_fixed_gaps(s: Sentence) -> None:
    """
    Takes a word standing inside a set phrase into the phrase.

    A fixed expression has to be contiguous, and a handful are not: the
    emphatic clitic of 'tenze sam', 'toz samo', 'tymze samym' is a word of its
    own, and 'skad tez inad' and 'to tez samo' have the free particle 'tez'
    between the two halves. The clitic was attached to the first half as an
    emphatic adverbial, which leaves a hole in the middle of the expression
    and the validator reports the gap.

    The particle is part of the expression -- 'tenze sam' is as set a phrase
    as 'ten sam' -- so make it a part. Only a word that is already a child of
    the head and lies strictly inside the span is taken; anything attached
    elsewhere belongs to the wider sentence and the expression is then
    genuinely discontinuous, which is a fact about the sentence and is left
    to be reported.

    :param Sentence s: The sentence to process
    """
    for head in s.tokens:
        if '-' in head.id:
            continue
        parts = [c for c in head.uchildren if c.udep_label == 'fixed']
        if not parts:
            continue
        first, last = int(head.id), max(int(p.id) for p in parts)
        for child in head.uchildren:
            if child.udep_label == 'fixed' or child.upos == 'PUNCT':
                continue
            if not first < int(child.id) < last:
                continue
            if any(True for _ in child.uchildren):
                # It carries a phrase of its own, so it is not a mere clitic.
                continue
            ChangeCollector.record(child.sentence.id, child.id,
                                   f"'{child.form}' made part of the fixed expression headed by "
                                   f"'{head.form}' ({head.id}): it stood inside it",
                                   module="postconversion.close_fixed_gaps")
            child.udep_label = 'fixed'
            child.data['eud'].clear()
            child.eud = {head.id: 'fixed'}
