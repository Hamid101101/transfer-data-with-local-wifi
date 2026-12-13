#!/usr/bin/env python3
"""Send a file or folder over the local network.

Usage:
    python send.py PATH --host RECEIVER_IP [options]

Run `python send.py --help` for every available option.
"""

import sys

from transfer.sender import main

if __name__ == "__main__":
    sys.exit(main())
