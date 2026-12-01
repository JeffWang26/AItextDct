"""Read a .env file into the environment so secrets stay off the command line.

The real environment always wins: a name already set is left alone, so
`AZURE_API_KEY_WILLS` from the shell takes precedence over the value in the file.

Standard library only -- this is a dozen lines of parsing, not a dependency.
"""
import os
from pathlib import Path

QUOTES = ("'", '"')


def parse_env(text):
    """Parse KEY=VALUE lines into a dict. Blank lines and # comments are skipped."""
    values = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('export '):
            line = line[len('export '):].lstrip()
        name, separator, value = line.partition('=')
        name = name.strip()
        # A key that silently fails to load is worse than a crash: it surfaces much later
        # as an authentication error with no hint that the file was the problem.
        if not separator or not name:
            raise ValueError(f'.env line {number} is not KEY=VALUE')
        value = value.strip()
        if len(value) >= 2 and value[0] in QUOTES and value[-1] == value[0]:
            value = value[1:-1]
        values[name] = value
    return values


def load_dotenv(path):
    """Set any name from `path` that the environment does not already define.

    Returns the sorted names taken from the file; () when there is no file to read.
    """
    path = Path(path)
    if not path.exists():
        return ()
    loaded = []
    for name, value in parse_env(path.read_text(encoding='utf-8')).items():
        if name not in os.environ:
            os.environ[name] = value
            loaded.append(name)
    return tuple(sorted(loaded))
