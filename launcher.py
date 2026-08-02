"""Entry point for running Wezzystrap from source or as a packaged executable."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))

from wezzystrap.app import main

if __name__ == '__main__':
    main()
