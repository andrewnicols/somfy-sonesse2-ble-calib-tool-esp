# PyInstaller entry point (see packaging/build_standalone.py).
import sys

from somfy_ble.cli import main

sys.exit(main())
