"""Wire protocol shared by the sender and the receiver.

A transfer starts with a small JSON header:

    [8-byte big-endian length][UTF-8 JSON: {"name": ..., "size": ...}]

followed by exactly ``size`` bytes of raw file data.
"""

from __future__ import annotations

import json
import socket

HEADER_LENGTH_SIZE = 8
MAX_HEADER_SIZE = 1024 * 1024


class ProtocolError(Exception):
    """The peer sent malformed or unexpected data."""


def recv_exact(sock: socket.socket, size: int) -> bytes:
    """Read exactly ``size`` bytes, or raise if the connection closes early."""
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        data = sock.recv(remaining)
        if not data:
            raise ConnectionError("Connection closed before the transfer finished")
        chunks.append(data)
        remaining -= len(data)
    return b"".join(chunks)


def send_header(sock: socket.socket, header: dict) -> None:
    payload = json.dumps(header).encode("utf-8")
    sock.sendall(len(payload).to_bytes(HEADER_LENGTH_SIZE, "big") + payload)


def recv_header(sock: socket.socket) -> dict:
    length = int.from_bytes(recv_exact(sock, HEADER_LENGTH_SIZE), "big")
    if not 0 < length <= MAX_HEADER_SIZE:
        raise ProtocolError(f"Invalid header length: {length}")

    try:
        header = json.loads(recv_exact(sock, length).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("Header is not valid UTF-8 JSON") from exc

    if not isinstance(header, dict):
        raise ProtocolError("Header must be a JSON object")
    return header


def human_size(size: int) -> str:
    """Format a byte count for humans."""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TB"


def local_ip_addresses() -> list[str]:
    """Best-effort list of this machine's non-loopback IPv4 addresses."""
    addresses: set[str] = set()

    # This does not send any traffic; it only asks the OS which interface
    # would be used to reach the internet.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            addresses.add(sock.getsockname()[0])
    except OSError:
        pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            addresses.add(info[4][0])
    except OSError:
        pass

    usable = sorted(ip for ip in addresses if not ip.startswith("127."))
    return usable or sorted(addresses)
