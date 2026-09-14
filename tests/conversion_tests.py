"""
Regression tests for the dependency conversion.

Each test converts a short CoNLL-X fragment and asserts something about the
result that the Universal Dependencies validator would otherwise have to catch.
The fragments are cut down from real MPDT sentences, so the structures they
exercise are the ones that actually occur; the sentence they came from is named
in each test.

Run with:

    python -m tests.conversion_tests
"""
from dependency.conversion import main as convert_dependencies
from morphosyntax.morphosyntax import convert_to_upos
from utils.classes import Sentence, Token

# Columns of the MPDT CoNLL-X input, in order. The eleventh is always empty.
COLUMNS = 11


def row(index: int, form: str, lemma: str, pos: str, tag: str, head: int, deprel: str, feats: str = '_') -> str:
    """Builds one input line. FEATS repeats the tag's attributes by default."""
    if feats == '_':
        feats = '|'.join(tag.split(':')[1:]) or '_'
    fields = [str(index), form, lemma, pos, tag, feats, str(head), deprel, '_', '_']
    return '\t'.join(fields + [''] * (COLUMNS - len(fields)))


def convert(rows: list[str], text: str | None = None) -> Sentence:
    """
    Runs a fragment through the whole conversion and returns the sentence.

    Pass ``text`` to have the converter build multiword tokens: it joins the
    words back together by looking them up in the running text, so without it
    no multiword token is ever created.
    """
    sentence = Sentence([Token(r) for r in rows])
    sentence.meta = {'sent_id': '1'}
    if text is not None:
        sentence.meta['text'] = text
    convert_to_upos(sentence, sentence.meta)
    convert_dependencies(sentence)
    return sentence


def labels(sentence: Sentence) -> dict[str, str]:
    """The converted relation of every word, by id."""
    return {t.id: t.udep_label for t in sentence.tokens if '-' not in t.id}


def heads(sentence: Sentence) -> dict[str, str]:
    """The converted governor of every word, by id."""
    return {t.id: (t.gov2.id if t.gov2 else '0') for t in sentence.tokens if '-' not in t.id}


def test_fixed_chain_is_flattened() -> None:
    """
    A multiword expression written as a chain attaches to its first element.

    MPDT 3 sentence 242, 'Czterykroć sto Tysięcy': the source points each
    element at the one before it, which UD rejects because a fixed expression
    may not have dependents of its own.
    """
    sentence = convert([
        row(1, 'Zostawiwszy', 'zostawić', 'pant', 'pant:perf', 0, 'root'),
        row(2, 'Czterykroć', 'czterykroć', 'advnum', 'advnum', 1, 'obj'),
        row(3, 'sto', 'sto', 'num', 'num:pl:acc:mnanim', 2, 'mwe'),
        row(4, 'Tysięcy', 'tysiąc', 'subst', 'subst:pl:gen:m', 3, 'mwe'),
    ])
    assert labels(sentence)['3'] in ('fixed', 'flat'), labels(sentence)
    assert heads(sentence)['4'] == '2', (
        f"the third element should attach to the first, not to the second: {heads(sentence)}")
    print('test_fixed_chain_is_flattened passed')


def test_determiner_keeps_no_relative_clause() -> None:
    """
    A relative clause moves off a determiner and onto the noun it determines.

    MPDT 3 sentence 360, 'w trzecim i czwartym pokoleniu tych którzy mię
    nienawidzą': the source hangs the clause off the demonstrative.
    """
    sentence = convert([
        row(1, 'pokoleniu', 'pokolenie', 'subst', 'subst:sg:loc:n', 0, 'root'),
        row(2, 'tych', 'ten', 'adj', 'adj:pl:gen:m:pos', 1, 'adjunct'),
        row(3, 'którzy', 'który', 'adj', 'adj:pl:nom:manim1:pos', 4, 'subj'),
        row(4, 'nienawidzą', 'nienawidzić', 'fin', 'fin:pl:ter:imperf', 2, 'adjunct_rc'),
    ])
    assert heads(sentence)['4'] == '1', (
        f"the relative clause should modify the noun, not its determiner: {heads(sentence)}")
    print('test_determiner_keeps_no_relative_clause passed')


def test_nominal_is_not_an_adverbial_modifier() -> None:
    """
    A nominal marked as an emphatic adjunct becomes an oblique.

    MPDT 3 sentence 273, 'nade wszystko': UD allows advmod only on ADV, ADJ,
    CCONJ, DET, PART and SYM.
    """
    sentence = convert([
        row(1, 'stał', 'stać', 'praet', 'praet:sg:m:perf', 0, 'root'),
        row(2, 'nade', 'nad', 'prep', 'prep:acc:wok', 1, 'adjunct_emph'),
        row(3, 'wszystko', 'wszystko', 'subst', 'subst:sg:acc:n', 2, 'comp'),
    ])
    assert labels(sentence)['3'].split(':')[0] == 'obl', labels(sentence)
    print('test_nominal_is_not_an_adverbial_modifier passed')


def test_imperative_particle_is_an_auxiliary() -> None:
    """
    'niechaj' stays an AUX even when the emphatic clitic is split off it.

    MPDT 3 sentence 342, 'Niechajże ... westchnie'. The clitic also has to move
    to the verb, because an auxiliary may not have dependents.
    """
    sentence = convert([
        row(1, 'Niechaj', 'niechaj', 'part', 'part', 3, 'imp'),
        row(2, 'że', 'ż', 'part', 'part:wok', 1, 'adjunct_emph'),
        row(3, 'westchnie', 'westchnąć', 'fin', 'fin:sg:ter:perf', 0, 'root'),
    ])
    token = sentence.dict_by_id['1']
    assert token.upos == 'AUX', f"'niechaj' should be an AUX, not {token.upos}"
    assert labels(sentence)['1'] == 'aux:imp', labels(sentence)
    assert heads(sentence)['2'] == '3', (
        f"the clitic should modify the verb, not the auxiliary: {heads(sentence)}")
    print('test_imperative_particle_is_an_auxiliary passed')


def test_half_attached_coordination_becomes_a_conjunct() -> None:
    """
    A second object that carries the conjunction is a conjunct of the first.

    MPDT 3 sentence 228, 'pobrał białychgłów ... i niewinnych dziatek', where
    the source attached both nouns to the verb.
    """
    sentence = convert([
        row(1, 'pobrał', 'pobrać', 'praet', 'praet:pl:manim1:perf', 0, 'root'),
        row(2, 'białychgłów', 'białagłowa', 'subst', 'subst:pl:gen:f', 1, 'obj'),
        row(3, 'i', 'i', 'conj', 'conj', 1, 'obj'),
        row(4, 'dziatek', 'dziatki', 'subst', 'subst:pl:gen:p2', 3, 'conjunct'),
    ])
    assert labels(sentence)['4'] == 'conj', labels(sentence)
    assert heads(sentence)['4'] == '2', (
        f"the second object should be a conjunct of the first: {heads(sentence)}")
    print('test_half_attached_coordination_becomes_a_conjunct passed')


def test_agreeing_pronoun_determines_the_noun() -> None:
    """
    Two agreeing nominals under one predicate are one phrase.

    MPDT 2000 sentence 108, 'toć to wszytko wyznawam', where the source makes
    both 'to' and 'wszytko' objects of the verb.
    """
    sentence = convert([
        row(1, 'to', 'to', 'subst', 'subst:sg:acc:n', 3, 'obj'),
        row(2, 'wszytko', 'wszytko', 'subst', 'subst:sg:acc:n', 3, 'obj'),
        row(3, 'wyznawam', 'wyznawać', 'fin', 'fin:sg:pri:imperf', 0, 'root'),
    ])
    assert labels(sentence)['1'] == 'det', labels(sentence)
    assert heads(sentence)['1'] == '2', heads(sentence)
    assert labels(sentence)['2'] == 'obj', labels(sentence)
    print('test_agreeing_pronoun_determines_the_noun passed')


def test_no_enhanced_edge_points_at_itself() -> None:
    """No word may be its own head in the enhanced graph."""
    sentence = convert([
        row(1, 'dał', 'dać', 'praet', 'praet:sg:m:perf', 0, 'root'),
        row(2, 'wiary', 'wiara', 'subst', 'subst:sg:gen:f', 1, 'obj'),
        row(3, 'inszej', 'inszy', 'adj', 'adj:sg:gen:f:pos', 2, 'adjunct'),
        row(4, 'Religii', 'religia', 'subst', 'subst:sg:gen:f', 3, 'conjunct'),
    ])
    for token in sentence.tokens:
        assert token.id not in token.eud, (
            f"token {token.id} has an enhanced edge to itself: {dict(token.eud)}")
    print('test_no_enhanced_edge_points_at_itself passed')


def test_coordinating_mark_does_not_cross_another_arc() -> None:
    """
    A mark between two clauses may not be left crossing an arc of the first.

    MPDT 1 sentence 315, 'widzisz jak ... stoi / bynajmniej się nie chwiejąc
    widzisz jak ...': the slash coordinates the two clauses, so the conversion
    hangs it on the second one, but the participial phrase after the slash
    still belongs to the first clause and the two arcs cross. Nothing above or
    below the second clause can hold the slash, so the repair has to look
    further afield -- at the first clause, which is right next to it.
    """
    sentence = convert([
        row(1, 'stoi', 'stać', 'fin', 'fin:sg:ter:imperf', 2, 'conjunct'),
        row(2, '/', '/', 'interp', 'interp', 0, 'root'),
        row(3, 'chwiejąc', 'chwiać', 'pcon', 'pcon:imperf', 1, 'adjunct'),
        row(4, 'widzisz', 'widzieć', 'fin', 'fin:sg:sec:imperf', 2, 'conjunct'),
    ])
    mark_head = heads(sentence)['2']
    assert mark_head != '4', (
        f"the slash was left on the second clause, crossing the arc 1 <- 3: {heads(sentence)}")
    assert mark_head in ('1', '3'), (
        f"the slash should join the clause it stands next to: {heads(sentence)}")
    print('test_coordinating_mark_does_not_cross_another_arc passed')


def test_enhanced_head_follows_the_basic_one() -> None:
    """
    A word moved by a later pass takes its enhanced edge with it.

    MPDT_1 sentence 831, 'Druga reguła jest: aby zmiarkował ...': the copula
    conversion makes the subordinate verb the predicate and re-points the
    subject at it, but the enhanced edge was written earlier and still named
    the subordinator.
    """
    sentence = convert([
        row(1, 'Druga', 'drugi', 'adjnum', 'adjnum:sg:nom:f:pos', 2, 'adjunct'),
        row(2, 'reguła', 'reguła', 'subst', 'subst:sg:nom:f', 3, 'subj'),
        row(3, 'jest', 'być', 'fin', 'fin:sg:ter:imperf', 0, 'root'),
        row(4, ':', ':', 'interp', 'interp', 3, 'punct'),
        row(5, 'aby', 'aby', 'comp', 'comp', 3, 'pd'),
        row(6, 'zmiarkował', 'zmiarkować', 'praet', 'praet:sg:m:perf', 5, 'comp_fin'),
    ])
    for token in sentence.tokens:
        if '-' in token.id or not token.eud:
            continue
        head = token.gov2.id if token.gov2 else '0'
        assert head in token.eud, (
            f"word {token.id} '{token.form}' has basic head {head} but enhanced "
            f"heads {sorted(token.eud)}")
    print('test_enhanced_head_follows_the_basic_one passed')


def test_clitic_inside_a_set_phrase_joins_it() -> None:
    """
    A fixed expression is not left with a hole in the middle.

    MPDT_2000 sentence 1429, 'tenże sam': the emphatic clitic is a word of
    its own and sits between the two halves of the expression, so attaching
    it as an emphatic adverbial makes the expression discontinuous.
    """
    sentence = convert([
        row(1, 'jest', 'być', 'fin', 'fin:sg:ter:imperf', 0, 'root'),
        row(2, 'ten', 'ten', 'adj', 'adj:sg:nom:m:pos', 1, 'pd'),
        row(3, 'że', 'ż', 'part', 'part:wok', 2, 'adjunct_emph'),
        row(4, 'sam', 'sam', 'adj', 'adj:sg:nom:m:pos', 2, 'mwe'),
    ])
    got = labels(sentence)
    assert got['4'] == 'fixed', got
    assert got['3'] == 'fixed', (
        f"the clitic stands inside the expression and should be part of it: {got}")
    print('test_clitic_inside_a_set_phrase_joins_it passed')


def test_a_korba_1_plural_gender_is_read_as_korba_2_read_it() -> None:
    """
    The KorBa 1 plural genders 'p1' and 'p2' survive the move to KorBa 2.0.

    The two tags mark a noun that has only plural forms: 'p1' a masculine
    personal one, 'p2' every other. MPDT_2000 is MPDT_1 retagged in KorBa 2.0,
    so what became of each of the 142 tokens is known, and 'dziatki' is one of
    the 64 that came out 'n:pt'.
    """
    sentence = convert([
        row(1, 'dziatek', 'dziatki', 'subst', 'subst:pl:gen:p2', 0, 'root'),
    ])
    feats = dict(sentence.dict_by_id['1'].ufeats)
    assert feats.get('Gender') == 'Neut', feats
    assert feats.get('Number') == 'Ptan', (
        f"a noun with plural forms only is a plurale tantum: {feats}")
    print('test_a_korba_1_plural_gender_is_read_as_korba_2_read_it passed')


def test_an_abbreviation_takes_the_part_of_speech_of_its_expansion() -> None:
    """
    'JW.' for 'jaśnie wielmożny' is an adjective, not an adverb.

    UD_Polish-PDB tags all 2170 of its abbreviations by what they stand for.
    Without the Middle Polish table 253 of the 475 abbreviations here fell
    through to ADV, which no noun phrase can take as a modifier.
    """
    sentence = convert([
        row(1, 'JW', 'jaśnie_wielmożny', 'brev', 'brev:pun', 2, 'adjunct'),
        row(2, 'Pana', 'pan', 'subst', 'subst:sg:gen:m', 0, 'root'),
    ])
    token = sentence.dict_by_id['1']
    assert token.upos == 'ADJ', f"'JW.' should be an ADJ, not {token.upos}"
    assert dict(token.ufeats).get('Abbr') == 'Yes', dict(token.ufeats)
    assert labels(sentence)['1'] == 'amod', labels(sentence)
    print('test_an_abbreviation_takes_the_part_of_speech_of_its_expansion passed')


def test_a_number_written_in_digits_quantifies_its_noun() -> None:
    """
    A digit counts a noun exactly as a spelled-out numeral does.

    MPDT_2000 sentence 1289, 'szeregów 16'. Digits were tagged X and only
    promoted to NUM after the dependency conversion had run, so the numeral
    pass never saw them and left the digit heading the phrase.
    """
    sentence = convert([
        row(1, 'szło', 'iść', 'praet', 'praet:sg:n:imperf', 0, 'root'),
        row(2, '16', '16', 'dig', 'dig', 1, 'subj'),
        row(3, 'koni', 'koń', 'subst', 'subst:pl:gen:m', 2, 'comp'),
    ])
    assert sentence.dict_by_id['2'].upos == 'NUM', sentence.dict_by_id['2'].upos
    assert heads(sentence)['3'] == '1', (
        f"the noun, not the digit, is the head of a quantified phrase: {heads(sentence)}")
    assert labels(sentence)['3'] == 'nsubj', labels(sentence)
    assert labels(sentence)['2'] == 'nummod', labels(sentence)
    print('test_a_number_written_in_digits_quantifies_its_noun passed')


def test_a_numeral_in_a_direct_case_is_marked_as_governing() -> None:
    """
    'pięć ksiąg' takes the ':gov' subtype, 'pięciu księgom' does not.

    A Polish numeral from five upwards stands in the nominative or accusative
    and forces the genitive on the noun; in the oblique cases it agrees with it
    instead. UD_Polish-PDB marks the first pattern 'nummod:gov' 1067 times.
    """
    governing = convert([
        row(1, 'było', 'być', 'praet', 'praet:sg:n:imperf', 0, 'root'),
        row(2, 'pięć', 'pięć', 'num', 'num:pl:nom:f', 1, 'subj'),
        row(3, 'ksiąg', 'księga', 'subst', 'subst:pl:gen:f', 2, 'comp'),
    ])
    assert labels(governing)['2'] == 'nummod:gov', labels(governing)
    agreeing = convert([
        row(1, 'przypatrywał', 'przypatrywać', 'praet', 'praet:sg:m:imperf', 0, 'root'),
        row(2, 'pięciu', 'pięć', 'num', 'num:pl:dat:f', 1, 'comp'),
        row(3, 'księgom', 'księga', 'subst', 'subst:pl:dat:f', 2, 'comp'),
    ])
    assert labels(agreeing)['2'] == 'nummod', labels(agreeing)
    print('test_a_numeral_in_a_direct_case_is_marked_as_governing passed')


def test_an_identifying_number_modifies_the_noun_it_identifies() -> None:
    """
    'Roku 1535' -- the year is a nominal modifier, not an adjective.

    While digits were tagged X the label table sent them to 'amod', which UD
    allows only of an ADJ.
    """
    sentence = convert([
        row(1, 'Roku', 'rok', 'subst', 'subst:sg:gen:m', 0, 'root'),
        row(2, '1535', '1535', 'dig', 'dig', 1, 'adjunct'),
    ])
    assert labels(sentence)['2'] == 'nmod', labels(sentence)
    print('test_an_identifying_number_modifies_the_noun_it_identifies passed')


def test_a_biaspectual_verb_records_both_aspects() -> None:
    """
    A verb the tagset calls 'biasp' is both imperfective and perfective.

    The mapping table held the placeholder 'XXX' and a later pass deleted the
    feature wholesale, so 136 verbs reached the output with no Aspect at all.
    """
    sentence = convert([
        row(1, 'ofiaruje', 'ofiarować', 'fin', 'fin:sg:ter:biasp', 0, 'root'),
    ])
    feats = dict(sentence.dict_by_id['1'].ufeats)
    assert feats.get('Aspect') == 'Imp,Perf', feats
    print('test_a_biaspectual_verb_records_both_aspects passed')


def test_a_word_the_tagger_could_not_place_is_not_called_foreign() -> None:
    """
    'Foreign=Yes' says a word belongs to another language, not that it is odd.

    The unknown-word flexemes were marked foreign wholesale, which claimed that
    of hundreds of ordinary Polish words the tagger simply did not recognise.
    """
    sentence = convert([
        row(1, 'przyszedł', 'przyjść', 'praet', 'praet:sg:m:perf', 0, 'root'),
        row(2, 'Rzegocki', 'Rzegocki', 'ign', 'ign', 1, 'subj'),
    ])
    feats = dict(sentence.dict_by_id['2'].ufeats)
    assert 'Foreign' not in feats, feats
    print('test_a_word_the_tagger_could_not_place_is_not_called_foreign passed')


def test_punctuation_never_heads_a_set_phrase() -> None:
    """
    In the fraction '1 / 4' the slash is punctuation, not the head.

    The head of a fixed expression is its first element, and punctuation is
    never one: a PUNCT head also picks up 'ExtPos=PUNCT', which is not a
    permitted value for Polish.
    """
    sentence = convert([
        row(1, 'ćwierć', 'ćwierć', 'subst', 'subst:sg:nom:f', 0, 'root'),
        row(2, '1', '1', 'dig', 'dig', 1, 'adjunct'),
        row(3, '/', '/', 'interp', 'interp', 2, 'mwe'),
        row(4, '4', '4', 'dig', 'dig', 3, 'mwe'),
    ])
    for token in sentence.tokens:
        if token.upos != 'PUNCT':
            continue
        assert not token.children_with_ud_label('fixed'), (
            f"punctuation {token.id} heads a fixed expression: {labels(sentence)}")
    print('test_punctuation_never_heads_a_set_phrase passed')


def test_the_outer_clause_keeps_the_subtyped_subject() -> None:
    """
    Of two subjects of one predicate it is the outer one that is subtyped.

    MPDT_2000 sentence 983, 'Kto jest, ktoby pomierzył ...'. UD puts ':outer'
    on the subject of the clause that contains the other, and here -- as in all
    four such sentences in the corpora -- the outer subject comes first.
    """
    sentence = convert([
        row(1, 'prawda', 'prawda', 'subst', 'subst:sg:nom:f', 3, 'subj'),
        row(2, 'rzecz', 'rzecz', 'subst', 'subst:sg:nom:f', 3, 'subj'),
        row(3, 'jest', 'być', 'fin', 'fin:sg:ter:imperf', 0, 'root'),
    ])
    got = labels(sentence)
    assert got['1'] == 'nsubj:outer', (
        f"the first subject is the outer clause's own: {got}")
    assert got['2'] == 'nsubj', got
    print('test_the_outer_clause_keeps_the_subtyped_subject passed')


def test_a_two_word_coordinator_is_one_unit() -> None:
    """
    'jako też' coordinates as one word, like Swedish 'vare sig'.

    The annotators typed most of these 'mwe' but a handful 'adjunct_emph', and
    those came out as emphatic adverbials of the conjunction instead.
    """
    sentence = convert([
        row(1, 'przyszedł', 'przyjść', 'praet', 'praet:sg:m:perf', 0, 'root'),
        row(2, 'ojciec', 'ojciec', 'subst', 'subst:sg:nom:m', 1, 'subj'),
        row(3, 'jako', 'jako', 'conj', 'conj', 1, 'subj'),
        row(4, 'też', 'też', 'part', 'part', 3, 'adjunct_emph'),
        row(5, 'syn', 'syn', 'subst', 'subst:sg:nom:m', 3, 'conjunct'),
    ])
    got = labels(sentence)
    assert got['4'] == 'fixed', (
        f"the second half of the coordinator belongs to it: {got}")
    assert heads(sentence)['4'] == '3', heads(sentence)
    print('test_a_two_word_coordinator_is_one_unit passed')


def test_a_multiword_token_is_not_mistaken_for_a_word() -> None:
    """
    A multiword token spans positions and so has no position of its own.

    'Niechże' is written as one word and analysed as two, which the CoNLL-U
    format records with a token numbered '1-2'. Anything that reads a token's
    neighbour has to cope with that: reading it as a number raises.
    """
    sentence = convert([
        row(1, 'Niech', 'niech', 'part', 'part', 3, 'imp'),
        row(2, 'że', 'ż', 'part', 'part:wok', 1, 'adjunct_emph'),
        row(3, 'będzie', 'być', 'fin', 'fin:sg:ter:imperf', 0, 'root'),
    ], text='Niechże będzie')
    span = sentence.dict_by_id['1-2']
    assert span.next is None and span.prev is None, (
        'a multiword token has no neighbour of its own')
    print('test_a_multiword_token_is_not_mistaken_for_a_word passed')


def test_a_sentence_has_exactly_one_root() -> None:
    """
    A coordinating conjunction may not be left holding the sentence.

    MPDT_2000 sentence 1596, 'Kto o swoich starania nie ma, wiary się zaprzał,
    i gorszy jest ni niewierny': the source roots all three clauses on the 'i'
    and labels the first of them a subject rather than a conjunct, so the
    coordination pass cannot tell which clause should become the head and every
    one of them is left attached to nothing.
    """
    sentence = convert([
        row(1, 'ma', 'mieć', 'fin', 'fin:sg:ter:imperf', 3, 'subj'),
        row(2, ',', ',', 'interp', 'interp', 3, 'conjunct'),
        row(3, 'i', 'i', 'conj', 'conj', 0, 'root'),
        row(4, 'zaprzał', 'zaprzać', 'praet', 'praet:sg:m:perf', 3, 'conjunct'),
    ])
    got = heads(sentence)
    roots = [token for token, head in got.items() if head == '0']
    assert roots == ['1'], f'the first clause should be the only root: {got}'
    assert labels(sentence)['1'] == 'root', labels(sentence)
    assert got['4'] == '1' and labels(sentence)['4'] == 'conj', (
        f'the other clause is a conjunct of the first: {got}')
    print('test_a_sentence_has_exactly_one_root passed')


def test_an_l_participle_records_its_agglutination() -> None:
    """
    'mógł' keeps the stem that can carry the movable ending, 'móg' does not.

    The tagset marks the distinction on the l-participle and the conversion was
    dropping it, though UD has a feature for it and UD_Polish-LFG uses it.
    """
    sentence = convert([
        row(1, 'mógł', 'móc', 'praet', 'praet:sg:m:imperf:nagl', 0, 'root'),
    ])
    feats = dict(sentence.dict_by_id['1'].ufeats)
    assert feats.get('Agglutination') == 'Nagl', feats
    print('test_an_l_participle_records_its_agglutination passed')


def main() -> None:
    """Runs every test in the module."""
    test_fixed_chain_is_flattened()
    test_determiner_keeps_no_relative_clause()
    test_nominal_is_not_an_adverbial_modifier()
    test_imperative_particle_is_an_auxiliary()
    test_half_attached_coordination_becomes_a_conjunct()
    test_agreeing_pronoun_determines_the_noun()
    test_no_enhanced_edge_points_at_itself()
    test_coordinating_mark_does_not_cross_another_arc()
    test_enhanced_head_follows_the_basic_one()
    test_clitic_inside_a_set_phrase_joins_it()
    test_a_korba_1_plural_gender_is_read_as_korba_2_read_it()
    test_an_abbreviation_takes_the_part_of_speech_of_its_expansion()
    test_a_number_written_in_digits_quantifies_its_noun()
    test_a_numeral_in_a_direct_case_is_marked_as_governing()
    test_an_identifying_number_modifies_the_noun_it_identifies()
    test_a_biaspectual_verb_records_both_aspects()
    test_a_word_the_tagger_could_not_place_is_not_called_foreign()
    test_punctuation_never_heads_a_set_phrase()
    test_the_outer_clause_keeps_the_subtyped_subject()
    test_a_two_word_coordinator_is_one_unit()
    test_a_multiword_token_is_not_mistaken_for_a_word()
    test_a_sentence_has_exactly_one_root()
    test_an_l_participle_records_its_agglutination()
    print('all conversion tests passed')


if __name__ == '__main__':
    main()
