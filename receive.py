#!/usr/bin/env python3
"""Receive files from another machine on the local network.

Usage:
    python receive.py [options]

The receiver prints its IP address; give that address to send.py.
Run `python receive.py --help` for every available option.
"""

import sys

from transfer.receiver import main

if __name__ == "__main__":
    sys.exit(main())
