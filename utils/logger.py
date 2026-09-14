"""
Logging configuration for the UD Converter.

This module provides logging configuration for the entire project.
"""
import logging
import os
import sys
from datetime import datetime
from types import FrameType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # utils.classes imports this module, so the token type can only be named
    # here for the checker's benefit.
    from utils.classes import Token


class ModuleFormatter(logging.Formatter):
    """
    Custom formatter to include module name in log records.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Formats a record with the package prefix stripped from its name."""
        record.name = record.name.removeprefix('ud_converter.')
        return super().format(record)


class LevelFilter(logging.Filter):
    """
    Allows only records whose levelno is between low and high, inclusive.
    """

    def __init__(self, low: int, high: int | None = None) -> None:
        """Admits one level, or a range of them when a second is given."""
        super().__init__()
        self.low = low
        self.high = high if high is not None else low

    def filter(self, record: logging.LogRecord) -> bool:
        """Answers whether the record's level falls in the admitted range."""
        return self.low <= record.levelno <= self.high


def setup_logging() -> logging.Logger:
    """
    Set up logging configuration for the project.

    :return: The configured logger for the ud_converter module
    """
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%y%m%d_%H%M%S')
    debug_log_file = os.path.join(log_dir, f'UD_{timestamp}-DEBUG.log')
    info_log_file = os.path.join(log_dir, f'UD_{timestamp}-WARNINGS.log')

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    debug_file_handler = logging.FileHandler(debug_log_file, encoding='utf-8')
    debug_file_handler.setLevel(logging.DEBUG)
    debug_file_handler.addFilter(LevelFilter(logging.DEBUG, logging.WARNING))
    debug_file_handler.setFormatter(ModuleFormatter('%(name)-40s - %(levelname)-8s - %(message)s'))

    info_file_handler = logging.FileHandler(info_log_file, encoding='utf-8')
    info_file_handler.setLevel(logging.INFO)
    info_file_handler.addFilter(LevelFilter(logging.INFO, logging.WARNING))
    info_file_handler.setFormatter(ModuleFormatter('%(name)-40s - %(levelname)-8s - %(message)s'))

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.addFilter(LevelFilter(logging.INFO))
    console_handler.setFormatter(ModuleFormatter('%(levelname)s: %(message)s'))

    root_logger.addHandler(debug_file_handler)
    root_logger.addHandler(info_file_handler)
    root_logger.addHandler(console_handler)

    caller_logger = logging.getLogger('ud_converter')
    caller_logger.info('WARNINGS are being saved to %s', info_log_file)
    caller_logger.info('DEBUG and WARNINGS are being saved to %s', debug_log_file)

    return caller_logger


logging.getLogger().propagate = False


# The package whose passes are worth naming in the log. A change is made deep
# inside a call chain, and what the reader wants to know is which pass made it.
LOGGED_PACKAGE = 'dependency.'


def calling_module() -> str:
    """
    Names the conversion pass that is currently running.

    Walks out of the logging machinery until it reaches a frame belonging to the
    dependency package and answers with that module's name, shortened. Reading
    the frame's own globals costs nothing; building a traceback, which is what
    this used to do, reads the source file of every frame from disk and was
    being done once per feature assignment.

    :return: The module name without its package, or 'conversion' if the change
        was not made by one of the passes
    :rtype: str
    """
    frame: FrameType | None = sys._getframe(2)
    while frame is not None:
        name = frame.f_globals.get('__name__', '')
        if name.startswith(LOGGED_PACKAGE):
            return name[len(LOGGED_PACKAGE):]
        frame = frame.f_back
    return 'conversion'


class ChangeCollector:
    """
    Collects all change events for tokens during dependency conversion.
    """

    events: list[tuple[str | None, str, str, str, str]] = []
    # How many warnings each pass has raised over the whole run. The per-sentence
    # events are cleared as each sentence is written out, so a count that is to
    # cover the run has to be kept separately.
    warnings: dict[str, int] = {}

    @classmethod
    def clear(cls) -> None:
        """
        Clears the list of events.
        """
        cls.events = []

    @classmethod
    def record(cls, sentence_id: str | None, token_id: str, message: str, module: str, level: str = 'DEBUG') -> None:
        """
        Records a change event for a token.
        :param module: dependency submodule name (e.g. 'edges.fixed') or 'conversion'
        :param level: 'DEBUG' or 'WARNING'
        """
        # Simply record the event; module should be provided by the caller
        cls.events.append((sentence_id, token_id, module, level, message))
        if level == 'WARNING':
            cls.warnings[module] = cls.warnings.get(module, 0) + 1

    @classmethod
    def get_events(cls) -> list[tuple[str | None, str, str, str, str]]:
        """
        Returns the list of recorded events as tuples (sentence_id, token_id, module, level, message).
        """
        return cls.events

    @classmethod
    def summary(cls) -> list[str]:
        """
        Reports how many warnings each pass raised, worst first.

        A run produces tens of thousands of log lines, so the one thing worth
        printing at the end is which passes could not do what they were asked.

        :return: One line per pass, or an empty list if nothing warned
        :rtype: list[str]
        """
        return [f'{count:6} {module}'
                for module, count in sorted(cls.warnings.items(),
                                            key=lambda kv: (-kv[1], kv[0]))]


class LoggingDict(dict[str, Any]):
    """
    A dict subclass that logs every set operation as a change event.
    """

    def __init__(self, token: 'Token', *args: Any, **kwargs: Any) -> None:
        """Remembers the token whose changes are to be reported."""
        super().__init__(*args, **kwargs)
        self.token = token

    def __setitem__(self, key: str, value: Any) -> None:
        """Sets one field and reports the change, naming the pass that made it."""
        old = self.get(key)
        super().__setitem__(key, value)
        if self.token.id != '0' and old != value:
            # Only record after token has been placed in a sentence
            if getattr(self.token, 'sentence', None) is None:
                return
            sid = self.token.sentence.id
            tid = self.token.id
            msg = f"{key} changed from {old} to {value} for '{self.token.form}'" if old not in [None, '', '_'] else f"{key} set to {value} for '{self.token.form}'"
            ChangeCollector.record(sid, tid, msg, module=calling_module(), level='DEBUG')

    def update(self, *args: Any, **kwargs: Any) -> None:
        """Sets several fields at once, reporting each of them."""
        for k, v in dict(*args, **kwargs).items():
            self[k] = v
