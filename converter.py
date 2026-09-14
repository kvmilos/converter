"""
Main module for converting dependency trees from CoNLL-X to UD CONLL-U.

This module provides the primary entry point for the MPDT to UD conversion tool.
It handles command-line arguments, coordinates the conversion pipeline,
and manages I/O operations.

Usage:
    python converter.py input_file.conll output_file.conllu [meta_file.json] [--tags-only]

--tags-only: if present, only performs POS -> UPOS conversion.
"""
import logging
import sys

from dependency.conversion import main as convert_dependencies
from morphosyntax.morphosyntax import convert_to_upos
from utils.io import load_meta, read_conll, write_ud_conll
from utils.logger import ChangeCollector, setup_logging

setup_logging()
logger = logging.getLogger('ud_converter')


def main() -> None:
    """
    Main function for the converter.

    Processes command-line arguments, reads input files, performs the conversion,
    and writes the results to the specified output file. Supports both full
    conversion and tags-only mode.
    """
    if len(sys.argv) < 3:
        print(f'Usage: python {sys.argv[0]} input_file.conll output_file.conllu [meta_file.json] [--tags-only]')
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]

    meta_file = None
    tags_only = False
    form = 'ud'

    for arg in sys.argv[3:]:
        if arg == '--tags-only':
            tags_only = True
            form = 'ud-tags-only'

        elif arg.endswith('.json'):
            meta_file = arg

    meta_data = load_meta(meta_file) if meta_file else {}

    logger.info('Reading input file %s', input_file)
    sentences = read_conll(input_file, meta_data)
    logger.info('Read %d sentences', len(sentences))

    if tags_only:
        logger.info('Performing tags-feats-only conversion.')
        for sentence in sentences:
            convert_to_upos(sentence, sentence.meta)
    else:
        logger.info('Performing full dependency conversion.')
        logger.info('Converting tags and feats.')
        for sentence in sentences:
            convert_to_upos(sentence, sentence.meta)
        logger.info('Converting dependencies.')
        for sentence in sentences:
            # clear previous events for this sentence
            ChangeCollector.clear()
            convert_dependencies(sentence)
            # Replay events in module grouping and token order from the sentence
            events = ChangeCollector.get_events()
            # map each token.id to its position in the sentence for ordering
            token_order = {tok.id: idx for idx, tok in enumerate(sentence.tokens)}
            # sort events by sentence ID (as int) then by token position
            events.sort(key=lambda e: (int(e[0] or 0), token_order.get(e[1], len(token_order))))
            # replay sorted events
            for sid, tid, module, level, msg in events:
                mod = module or 'conversion'
                lg = logging.getLogger(f"ud_converter.dependency.{mod}")
                if level == 'DEBUG':
                    lg.debug("S%-5s T%-5s- %s", sid, tid, msg)
                else:
                    lg.warning("S%-5s T%-5s- %s", sid, tid, msg)
            # Clear events after replay
            ChangeCollector.clear()

    logger.info('Writing output to %s', output_file)
    write_ud_conll(sentences, output_file, meta_data, form)
    summary = ChangeCollector.summary()
    if summary:
        logger.info('Warnings by pass:')
        for line in summary:
            logger.info('  %s', line)
    logger.info('Conversion completed.')


if __name__ == '__main__':
    main()
