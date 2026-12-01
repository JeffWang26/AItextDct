#!/usr/bin/env python3
"""Project entry point. Run `python run.py` for the available stages."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from aitextdct.cli import main

if __name__ == '__main__':
    main()
