"""Command-line and environment configuration.

Every value the tool uses can be set from the command line. Environment
variables are only used as fallback defaults, so the code never has to be
edited between runs.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Callable, TypeVar

ENV_PREFIX = "TRANSFER_"

DEFAULT_PORT = 5555
DEFAULT_RECEIVER_HOST = "0.0.0.0"
DEFAULT_SAVE_DIR = "received_files"
DEFAULT_CHUNK_SIZE = 64 * 1024
DEFAULT_CONNECT_TIMEOUT = 30.0

T = TypeVar("T")


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not an integer") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return number


def positive_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not a number") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return number


def port_number(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not a port number") from exc
    if not 1 <= number <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return number


def _env(name: str) -> str | None:
    return os.getenv(f"{ENV_PREFIX}{name}")


def _env_value(name: str, default: T, convert: Callable[[str], T]) -> T:
    """Read ``TRANSFER_<name>`` and validate it, falling back to ``default``."""
    raw = _env(name)
    if raw is None:
        return default
    try:
        return convert(raw)
    except argparse.ArgumentTypeError as exc:
        raise SystemExit(f"Invalid {ENV_PREFIX}{name}={raw!r}: {exc}") from exc


def sender_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="send",
        description="Send a file or folder to another machine on the local network.",
    )
    parser.add_argument(
        "path",
        type=Path,
        help="File or folder to send.",
    )
    parser.add_argument(
        "-H",
        "--host",
        default=_env("HOST"),
        help="Receiver IP/host, printed by receive.py (env: TRANSFER_HOST).",
    )
    parser.add_argument(
        "-p",
        "--port",
        type=port_number,
        default=_env_value("PORT", DEFAULT_PORT, port_number),
        help=f"Receiver port (default: {DEFAULT_PORT}, env: TRANSFER_PORT).",
    )
    parser.add_argument(
        "--zip",
        action="store_true",
        help="Zip the path before sending (folders are always zipped).",
    )
    parser.add_argument(
        "--keep-zip",
        action="store_true",
        help="Keep the generated .zip next to the original path.",
    )
    parser.add_argument(
        "--chunk-size",
        type=positive_int,
        default=_env_value("CHUNK_SIZE", DEFAULT_CHUNK_SIZE, positive_int),
        metavar="BYTES",
        help=(
            f"Bytes read per network write (default: {DEFAULT_CHUNK_SIZE}, "
            "env: TRANSFER_CHUNK_SIZE)."
        ),
    )
    parser.add_argument(
        "--timeout",
        type=positive_float,
        default=_env_value(
            "CONNECT_TIMEOUT", DEFAULT_CONNECT_TIMEOUT, positive_float
        ),
        metavar="SECONDS",
        help=(
            "Connection timeout in seconds "
            f"(default: {DEFAULT_CONNECT_TIMEOUT:g}, env: TRANSFER_CONNECT_TIMEOUT)."
        ),
    )
    return parser


def receiver_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receive",
        description="Receive files from another machine on the local network.",
    )
    parser.add_argument(
        "-H",
        "--host",
        default=_env("HOST") or DEFAULT_RECEIVER_HOST,
        help=(
            "Address to listen on (default: 0.0.0.0 = all interfaces, "
            "env: TRANSFER_HOST)."
        ),
    )
    parser.add_argument(
        "-p",
        "--port",
        type=port_number,
        default=_env_value("PORT", DEFAULT_PORT, port_number),
        help=f"Port to listen on (default: {DEFAULT_PORT}, env: TRANSFER_PORT).",
    )
    parser.add_argument(
        "-d",
        "--save-dir",
        type=Path,
        default=Path(_env("SAVE_DIR") or DEFAULT_SAVE_DIR),
        help=(
            f"Directory where files are saved (default: {DEFAULT_SAVE_DIR}, "
            "env: TRANSFER_SAVE_DIR)."
        ),
    )
    parser.add_argument(
        "--chunk-size",
        type=positive_int,
        default=_env_value("CHUNK_SIZE", DEFAULT_CHUNK_SIZE, positive_int),
        metavar="BYTES",
        help=(
            f"Bytes read per network read (default: {DEFAULT_CHUNK_SIZE}, "
            "env: TRANSFER_CHUNK_SIZE)."
        ),
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing files instead of saving with a numbered name.",
    )
    parser.add_argument(
        "--no-unzip",
        action="store_true",
        help="Do not automatically extract received .zip archives.",
    )
    parser.add_argument(
        "--keep-archive",
        action="store_true",
        help="Keep the received .zip after it has been extracted.",
    )
    return parser
