"""
Module for the conversion of coordination structures to Universal Dependencies format.

This module handles the conversion of various types of coordination structures:
- Standard coordination with conjunctions (e.g., 'Siedzi i czyta.')
- Coordination with punctuation marks (e.g., 'Siedzi, czyta.')
- Coordination with compound conjunctions (e.g., 'przy czym', 'przy tym')
- Pre-conjunctions (e.g., the first 'albo' in 'albo ... albo ...')
- Shared dependents across conjuncts

The conversion follows Universal Dependencies guidelines, making the first conjunct
the head of the coordination structure and attaching coordinating conjunctions to
the immediately succeeding conjunct.
"""
import re

from dependency.labels import convert_label as cl
from utils.classes import Sentence, Token
from utils.logger import ChangeCollector

# Regular expressions for identifying shared dependents
RE_SHARED = re.compile(r'^(subj|obj|adjunct|comp|cop|obl|cond|aux|vocative|app|pd|orphan|item|aglt|refl|imp|ne|cneg)')
RE_SHARED2 = re.compile(r'(cop|case|mark|det:numgov|nummod)')


def convert_coordination(s: Sentence) -> None:
    """
    Converts coordination structures from MPDT format to UD format.

    This function identifies different types of coordination structures and applies
    the appropriate conversion function based on the syntactic context.

    :param Sentence s: The sentence to convert
    """
    # Process tokens in post-order to handle nested structures correctly
    for t in s.post_order_tokens():
        gov = t.gov2
        if not gov:
            ChangeCollector.record(t.sentence.id, t.id, f"Skipping: Token '{t.form}' has no governor", module="structures.coordination0", level='WARNING')
            continue
        # Coordination with a coordinating conjunction, e.g. "Siedzi i czyta."
        if t.upos == 'CCONJ' and t.children_with_label('conjunct') and t.gov_id:
            coordination(t, gov)
            ChangeCollector.record(t.sentence.id, t.id, f"Converted coordination structure: '{t.form}'", module="structures.coordination1")

        # Coordination with the compound conjunctions "przy czym", "przy tym"
        elif t.lemma == 'przy' and t.next and t.next.form in ['czym', 'tym'] and t.children_with_label('conjunct') and t.gov:
            # Mark the compound conjunction as fixed
            if t.next and t.next.gov == t and t.next.dep_label == 'mwe':
                t.next.udep_label = 'fixed'
            coordination(t, gov)
            ChangeCollector.record(t.sentence.id, t.id, f"Converted coordination structure: '{t.form}'", module="structures.coordinatio2")

        # Coordination with a punctuation mark used as a conjunction, e.g. "Siedzi, czyta."
        elif t.upos == 'PUNCT' and t.children_with_label('conjunct') and t.ugov_id:
            conjuncts = t.children_with_label('conjunct')
            if t.udep_label != 'conj' and conjuncts and conjuncts[0].udep_label not in ['punct', 'cc']:
                coordination(t, gov, True)
                ChangeCollector.record(t.sentence.id, t.id, f"Converted coordination structure: '{t.form}'", module="structures.coordination3")
            else:
                # Treatment of cases with a conjunct realized as a coordination
                # e.g. "nie wziął udziału, ale teraz to wszystko odrobi, nadgoni"
                if t.udep_label == 'conj' and t.children_with_label('conjunct'):
                    coordination(t, gov, True, ud_label='conj')
                    ChangeCollector.record(t.sentence.id, t.id, f"Converted coordination structure: '{t.form}'", module="structures.coordination4")
                else:
                    ChangeCollector.record(t.sentence.id, t.id, f"No conversion for coordination structure: '{t.form}'", module="structures.coordination5", level='WARNING')


def coordination(t: Token, gov: Token, punct_conj: bool = False, ud_label: str | None = None) -> None:
    """
    Converts a coordination structure to UD format.

    This function handles the core conversion of coordination structures, including
    the reattachment of conjuncts, shared dependents, and other elements.

    :param Token t: The conjunction token (CCONJ or PUNCT)
    :param Token gov: The governor token
    :param bool punct_conj: Whether the coordination uses punctuation as a conjunction
    :param str ud_label: Optional specific UD label to use for the coordination
    """
    # Split the dependents of the conjunction token
    children = t.uchildren + [c for c in t.children if c.ugov_id == '_']
    # conjuncts (coordinated elements)
    conjuncts = [c for c in children if c.udep_label == '_' and c.dep_label == 'conjunct']
    # pre-conjunctions (e.g., the first 'albo' in 'albo ... albo ...')
    pre_coords = [c for c in children if c.udep_label == '_' and c.dep_label == 'pre_coord' and int(c.id) < int(t.id)]
    # Punctuation marks
    puncts = [c for c in children if c.dep_label == 'punct']
    # Shared dependents (arguments and modifiers shared by all conjuncts)
    shared = [c for c in children if (c not in conjuncts + pre_coords + puncts
              and c.udep_label != 'fixed'
              and (RE_SHARED.search(c.dep_label)
                   or (RE_SHARED2.search(c.udep_label) if c.udep_label != '_' else RE_SHARED2.search(c.dep_label))
                   or (c.dep_label == 'mwe' and c.pos == 'brev')
                   or (c.dep_label == 'mwe' and c.pos == 'subst' and c.form != 'czym')))]
    # Other dependents
    other = [c for c in children if c not in conjuncts + pre_coords + puncts + shared]

    if not conjuncts or len(conjuncts) < 1:
        return

    # main_c is the first coordinated conjunct, which is the head in UD
    main_c = sorted(conjuncts, key=lambda x: int(x.id))[0]

    # Conversion of coordination structures with punctuation marks
    if punct_conj:
        # Attach the first conjunct to the governor
        if t.gov_id:
            ChangeCollector.record(t.sentence.id, main_c.id, f"Converting punctuation '{t.form}' with conjunct '{main_c.form}'", module="structures.coordination6")
            main_c.ugov_id = gov.id
            main_c.gov_id = gov.id
            if t.udep_label not in ['conj', 'punct']:
                main_c.udep_label = ud_label if ud_label else t.udep_label
            else:
                main_c.udep_label = '_'
            if t.dep_label not in ['conjunct', 'punct']:
                main_c.dep_label = t.dep_label

        # Handle enhanced dependencies
        if t.dep_label == 'conjunct':
            # Add enhanced dependency from the super-governor to the main conjunct
            if t.gov and t.gov.gov_id and (not t.gov.gov or len(t.gov.gov.children_with_label('conjunct')) == 0):
                ChangeCollector.record(t.sentence.id, main_c.id, f"Adding eud {t.gov.gov_id}: {cl(t.gov)} to '{main_c.form}'", module="structures.coordination-eud1")
                main_c.eud = {t.gov.gov_id: cl(t.gov, n=gov)}
        elif t.gov_id and t.gov_id not in main_c.eud and (not t.gov or t.gov.pos != 'conj') and (not t.gov or t.gov.upos != 'PUNCT'):
            ChangeCollector.record(t.sentence.id, main_c.id, f"Adding eud {t.gov_id}: {cl(t.gov) if t.gov else 'root'} to '{main_c.form}'", module="structures.coordination-eud2")
            main_c.eud = {t.gov_id: cl(main_c) if t.gov else 'root'}

        puncts.append(t)

    # Conversion of coordination structures with conjunctions
    else:
        # Attach the first conjunct to the governor
        ChangeCollector.record(t.sentence.id, main_c.id, f"Attaching first conjunct '{main_c.form}' to governor '{gov.form}' with dep_label '{t.dep_label}' and udep_label '{ud_label if ud_label else t.udep_label}'", module="structures.coordination7")
        main_c.ugov = gov
        main_c.gov = gov
        main_c.udep_label = ud_label if ud_label else t.udep_label
        main_c.dep_label = t.dep_label
        t.udep_label = 'cc'

        # Find the next conjunct after the conjunction
        next_conjunct = find_gov(conjuncts, t)
        if next_conjunct:
            # Attach the conjunction to the next conjunct (UD v2 guideline)
            ChangeCollector.record(t.sentence.id, t.id, f"Converting conjunction '{t.form}' with conjunct '{next_conjunct.form}'", module="structures.coordination8")
            t.ugov = next_conjunct
            t.gov = next_conjunct
        else:
            # If no next conjunct, attach to the main conjunct
            ChangeCollector.record(t.sentence.id, t.id, f"Converting conjunction '{t.form}' with main conjunct '{main_c.form}'", module="structures.coordination9")
            t.ugov = main_c
            t.gov = main_c

            # Handle enhanced dependencies
            if gov and t.dep_label != 'conjunct' and cl(main_c, gov=gov) != '_' and gov.id not in main_c.eud:
                ChangeCollector.record(t.sentence.id, main_c.id, f"Adding eud {gov.id}: {cl(main_c)} to '{main_c.form}'", module="structures.coordination-eud3")
                main_c.eud = {gov.id: cl(main_c)}

    # Process other elements of the coordination structure
    process_puncts(puncts, conjuncts)
    process_conjuncts(conjuncts, main_c, t, gov)
    process_precoords(pre_coords, conjuncts)
    process_shared(shared, conjuncts, main_c)
    process_other(other, conjuncts, main_c, t)


def find_gov(tokens: list[Token], t: Token) -> Token | None:
    """
    Finds the governor token from the given list.

    :param List[Token] tokens: List of tokens
    :param Token t: The token
    :return: The governor token from the given list, or None if not found
    :rtype: Token | None
    """
    # Sort tokens by ID
    sorted_tokens = sorted(tokens, key=lambda x: int(x.id))
    if int(t.id) < int(sorted_tokens[0].id) or int(t.id) > int(sorted_tokens[-1].id):
        # If the token is before the first token in the list, return the first token
        return sorted_tokens[0]

    # Find the first token (in the list) that comes after the specified token
    for c in sorted_tokens:
        if int(c.id) > int(t.id):
            return c

    return None


def process_conjuncts(conjuncts: list[Token], main_c: Token, t: Token, gov: Token) -> None:
    """
    Processes the conjuncts in a coordination structure.

    :param List[Token] conjuncts: List of conjunct tokens
    :param Token main_c: The main (first) conjunct
    :param Token t: The conjunction token
    :param Token gov: The governor token
    """
    # Skip the main conjunct
    for c in conjuncts:
        if c != main_c:
            # Attach other conjuncts to the main conjunct with 'conj' relation
            ChangeCollector.record(t.sentence.id, c.id, f"Converting conjunct '{c.form}' with main conjunct '{main_c.form}'", module="structures.coordination10")
            c.ugov = main_c
            c.gov_id = main_c.id
            c.udep_label = 'conj'
            if c.pos == 'conj' and [cc for cc in c.children_with_label('conjunct') if cc.udep_label == '_']:
                min_cc = min([cc for cc in c.children_with_label('conjunct') if cc.udep_label == '_'], key=lambda x: int(x.id))
                ChangeCollector.record(t.sentence.id, min_cc.id, f"Adding eud {main_c.id}: 'conj' to '{min_cc.form}'", module="structures.coordination-eud4")
                min_cc.eud = {main_c.id: 'conj'}
            else:
                ChangeCollector.record(t.sentence.id, c.id, f"Adding eud {main_c.id}: 'conj' to '{c.form}'", module="structures.coordination-eud5")
                c.eud = {main_c.id: 'conj'}
            if t.dep_label == 'conjunct' and (gov != t.gov2 or t.udep_label == '_'):
                # The enhanced 'conj' points at the nearest not-yet-converted
                # conjunct of the governor. Some coordinations have none left
                # by this point; then the plain conj edge added above stands.
                pending = [cc for cc in gov.children_with_label('conjunct') if cc.udep_label == '_' or cc.ugov != cc.gov]
                if pending:
                    temp_c = min(pending, key=lambda x: int(x.id))
                    temp_successors = [cc for cc in temp_c.children_with_label('conjunct') if cc.udep_label == '_' or cc.ugov != cc.gov]
                    if temp_successors:
                        temp2 = min(temp_successors, key=lambda x: int(x.id))
                        ChangeCollector.record(t.sentence.id, c.id, f"Adding eud {temp_c.id}: 'conj' to '{temp2.form}'", module="structures.coordination-eud6")
                        c.eud = {temp2.id: 'conj'}
                    else:
                        ChangeCollector.record(t.sentence.id, c.id, f"Adding eud {temp_c.id}: 'conj' to '{temp_c.form}'", module="structures.coordination-eud7")
                        c.eud = {temp_c.id: 'conj'}
            else:
                # shared argument, eg. "ministrowie i generałowie" - here is the conversion of the second conjunct, i.e. "generałowie"
                if gov.id not in c.eud and gov.upos == 'CCONJ':
                    enhanced_conjuncts = []
                    for govc in gov.children_with_label('conjunct'):
                        if govc.udep_label == '_':
                            # if conjunct is a conjunction, then we have a coordination structure and we need to find the first conjunct of this coordination
                            if govc.pos == 'conj':
                                nested = [cc for cc in govc.children_with_label('conjunct') if cc.udep_label == '_']
                                enhanced_conjuncts.append(min(nested, key=lambda x: int(x.id)) if nested else govc)
                            else:
                                enhanced_conjuncts.append(govc)
                    if enhanced_conjuncts:
                        for ec in enhanced_conjuncts:
                            ChangeCollector.record(t.sentence.id, c.id, f"Adding eud {ec.id}: '{cl(t)}' to '{c.form}'", module="structures.coordination-eud8")
                            if ec.upos != 'PUNCT':
                                c.eud = {ec.id: cl(main_c, n=t, gov=sorted(enhanced_conjuncts, key=lambda x: int(x.id))[0], relation_gov=gov)}
                else:
                    if c.pos == 'conj' and [cc for cc in c.children_with_label('conjunct') if cc.udep_label == '_']:
                        min_cc = min([cc for cc in c.children_with_label('conjunct') if cc.udep_label == '_'], key=lambda x: int(x.id))
                        ChangeCollector.record(t.sentence.id, c.id, f"Adding eud {min_cc.id}: '{cl(t)}' to '{min_cc.form}'", module="structures.coordination-eud9")
                        min_cc.eud = {gov.id: cl(t)}
                    elif gov.id:
                        ChangeCollector.record(t.sentence.id, c.id, f"Adding eud {gov.id}: '{cl(main_c)}' to '{c.form}'", module="structures.coordination-eud10")
                        if gov.upos != 'PUNCT':
                            c.eud = {gov.id: main_c.udep_label}
                        else:
                            c.eud = {'gov_'+main_c.id: '_'}


def process_puncts(puncts: list[Token], conjuncts: list[Token]) -> None:
    """
    Processes punctuation marks in a coordination structure.

    :param List[Token] puncts: List of punctuation tokens
    :param List[Token] conjuncts: List of conjunct tokens
    """
    for p in puncts:
        # Find the nearest conjunct after the punctuation
        next_token = find_gov(conjuncts, p)
        if next_token:
            ChangeCollector.record(p.sentence.id, p.id, f"Converting punctuation '{p.form}' with conjunct '{next_token.form}'", module="structures.coordination11")
            p.ugov = next_token
            p.gov_id = next_token.id
            p.udep_label = 'punct'


def process_precoords(pre_coords: list[Token], conjuncts: list[Token]) -> None:
    """
    Processes pre-conjunctions in a coordination structure, e.g., the first "albo" in "albo ... albo ...".

    :param List[Token] pre_coords: List of pre-conjunction tokens
    :param List[Token] conjuncts: List of conjunct tokens
    """
    for pre in pre_coords:
        # Find conjuncts that come after the pre-conjunction
        later_conjuncts = [c for c in conjuncts if int(c.id) > int(pre.id)]

        if later_conjuncts:
            # Attach pre-conjunction to the nearest following conjunct
            ChangeCollector.record(pre.sentence.id, pre.id, f"Converting pre-conjunction '{pre.form}' with conjunct '{later_conjuncts[0].form}'", module="structures.coordination12")
            pre.ugov = min(later_conjuncts, key=lambda x: int(x.id))
            pre.gov_id = min([c.id for c in later_conjuncts])
            pre.udep_label = 'cc:preconj'
            pre.dep_label = 'pre_coord'


def process_shared(shared: list[Token], conjuncts: list[Token], main_c: Token) -> None:
    """
    Processes shared dependents in a coordination structure.

    :param List[Token] shared: List of shared dependent tokens
    :param List[Token] conjuncts: List of conjunct tokens
    :param Token main_c: The main (first) conjunct
    """
    for s in shared:
        # Attach shared dependent to the main conjunct
        ChangeCollector.record(s.sentence.id, s.id, f"Converting shared dependent '{s.form}' with main conjunct '{main_c.form}'", module="structures.coordination13")
        s.ugov = main_c
        s.gov_id = main_c.id
        s.udep_label = cl(s, gov=main_c)

        # Enhanced dependencies for shared dependents
        for con in conjuncts:
            ChangeCollector.record(s.sentence.id, s.id, f"Adding eud {con.id}: {cl(s)} to '{s.form}'", module="structures.coordination-eud11")
            if con.upos != 'PUNCT':
                s.eud = {con.id: cl(s)}


def process_other(other: list[Token], conjuncts: list[Token], main_c: Token, t: Token) -> None:
    """
    Processes other dependents in a coordination structure.

    :param List[Token] other: List of other dependent tokens
    :param Token main_c: The main (first) conjunct
    :param Token t: The conjunction token
    """
    for o in other:
        if o.dep_label == 'mwe':
            # Multiword expressions are handled separately
            pass

        # Coordinating conjunction with a conjunct realized as a coordination
        # e.g. "zaś" in "Mulla zaś ... pozostawal niewidzalny, bez twarzy."
        elif o.upos == 'CCONJ' and o.udep_label == 'cc':
            ChangeCollector.record(o.sentence.id, o.id, f"Converting coordinating conjunction '{o.form}' with conjunct '{main_c.form}'", module="structures.coordination14")
            o.ugov = main_c
            o.gov_id = main_c.id
            o.udep_label = 'cc'
            ChangeCollector.record(o.sentence.id, o.id, f"Adding eud {main_c.id}: 'cc' to '{o.form}'", module="structures.coordination-eud12")
            o.eud = {main_c.id: 'cc'}

        # Punctuation with special handling
        elif o.pos == 'interp' and t.pos == 'conj' and o.dep_label != 'punct' and not o.children:
            ChangeCollector.record(o.sentence.id, o.id, f"Converting punctuation '{o.form}' with conjunct '{main_c.form}'", module="structures.coordination15")
            o.ugov = main_c
            o.gov_id = main_c.id
            o.udep_label = 'punct'

        # Subordinating conjunction with a dependent realized as a coordination
        # e.g. "bo" in "... tworząc jeziora ..., bo głęboka płyta ... uległa zgnieceniu, a wody zapełniły ..."
        elif o.upos == 'SCONJ' and o.udep_label == 'mark':
            ChangeCollector.record(o.sentence.id, o.id, f"Converting subordinating conjunction '{o.form}' with conjunct '{main_c.form}'", module="structures.coordination16")
            o.ugov = main_c
            o.gov_id = main_c.id
            o.udep_label = 'mark'
            for con in conjuncts:
                ChangeCollector.record(o.sentence.id, o.id, f"Adding eud {con.id}: 'mark' to '{o.form}'", module="structures.coordination-eud13")
                if con.upos != 'PUNCT':
                    o.eud = {con.id: 'mark'}

        # Default case
        else:
            ChangeCollector.record(o.sentence.id, o.id, f"Converting other dependent '{o.form}' with main conjunct '{main_c.form}'", module="structures.coordination17")
            o.ugov = main_c
            o.gov_id = main_c.id
            o.udep_label = 'mark'
