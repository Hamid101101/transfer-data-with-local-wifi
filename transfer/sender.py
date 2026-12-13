"""Sending side: zip folders when needed and stream files to the receiver."""

from __future__ import annotations

import os
import socket
import tempfile
import zipfile
from pathlib import Path

from .config import sender_parser
from .progress import tqdm
from .protocol import human_size, send_header


def _archive_path(source: Path, keep_zip: bool) -> Path:
    """Where the temporary (or kept) zip archive should live."""
    source = source.resolve()
    label = source.name or "archive"

    if keep_zip:
        return source.parent / f"{label}.zip"

    try:
        fd, name = tempfile.mkstemp(
            prefix=f".{label}-", suffix=".zip", dir=source.parent
        )
    except OSError:
        fd, name = tempfile.mkstemp(prefix=f"{label}-", suffix=".zip")
    os.close(fd)
    return Path(name)


def _create_zip(source: Path, archive: Path) -> None:
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        if source.is_dir():
            files = [item for item in source.rglob("*") if item.is_file()]
            for item in tqdm(files, desc="Zipping", unit="file"):
                zf.write(item, item.relative_to(source.parent))
        else:
            zf.write(source, source.name)


def send_file(
    filepath: Path,
    host: str,
    port: int,
    *,
    chunk_size: int,
    timeout: float,
) -> bool:
    """Send one file to ``host:port``."""
    filepath = Path(filepath).expanduser()

    if not filepath.is_file():
        print(f"❌ File not found: {filepath}")
        return False

    try:
        file_size = filepath.stat().st_size
    except OSError as exc:
        print(f"❌ Cannot read {filepath}: {exc}")
        return False

    print("=" * 50)
    print("📤 FILE SENDER")
    print("=" * 50)
    print(f"File    : {filepath.name}")
    print(f"Size    : {human_size(file_size)}")
    print(f"Target  : {host}:{port}")
    print("=" * 50 + "\n")

    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(None)
            print("✓ Connected!\n")

            send_header(sock, {"name": filepath.name, "size": file_size})

            with filepath.open("rb") as source:
                with tqdm(
                    total=file_size,
                    unit="B",
                    unit_scale=True,
                    desc="Sending",
                ) as progress:
                    while chunk := source.read(chunk_size):
                        sock.sendall(chunk)
                        progress.update(len(chunk))

    except ConnectionRefusedError:
        print(f"❌ Connection refused. Is receive.py running on {host}:{port}?")
    except TimeoutError:
        print(f"❌ Connection to {host}:{port} timed out after {timeout:g}s.")
    except OSError as exc:
        print(f"❌ Network error: {exc}")
    except KeyboardInterrupt:
        print("\n⚠ Transfer cancelled.")
    else:
        print(f"\n✓ File sent successfully: {filepath.name}")
        return True

    return False


def zip_and_send(
    path: Path,
    host: str,
    port: int,
    *,
    chunk_size: int,
    timeout: float,
    keep_zip: bool,
) -> bool:
    """Zip a file or folder, send the archive, then remove it unless kept."""
    path = Path(path).expanduser()

    if not path.exists():
        print(f"❌ Path not found: {path}")
        return False

    archive = _archive_path(path, keep_zip)
    print(f"📦 Zipping: {path.name} → {archive}")

    try:
        _create_zip(path, archive)
        print(f"✓ Zipped: {human_size(archive.stat().st_size)}\n")
        return send_file(
            archive,
            host,
            port,
            chunk_size=chunk_size,
            timeout=timeout,
        )
    except OSError as exc:
        print(f"❌ Zip error: {exc}")
        return False
    finally:
        if not keep_zip and archive.exists():
            archive.unlink()
            print(f"🗑  Temporary archive removed: {archive.name}")


def send_path(
    path: Path,
    host: str,
    port: int,
    *,
    chunk_size: int,
    timeout: float,
    force_zip: bool,
    keep_zip: bool,
) -> bool:
    """Send a file directly, or zip it first when requested / needed."""
    path = Path(path).expanduser()

    if not path.exists():
        print(f"❌ Path not found: {path}")
        return False

    if path.is_dir() or force_zip:
        return zip_and_send(
            path,
            host,
            port,
            chunk_size=chunk_size,
            timeout=timeout,
            keep_zip=keep_zip,
        )

    return send_file(
        path,
        host,
        port,
        chunk_size=chunk_size,
        timeout=timeout,
    )


def main(argv: list[str] | None = None) -> int:
    parser = sender_parser()
    args = parser.parse_args(argv)

    if not args.host:
        parser.error("a receiver address is required: use --host or set TRANSFER_HOST")

    try:
        ok = send_path(
            args.path,
            args.host,
            args.port,
            chunk_size=args.chunk_size,
            timeout=args.timeout,
            force_zip=args.zip,
            keep_zip=args.keep_zip,
        )
    except KeyboardInterrupt:
        print("\n⚠ Cancelled.")
        return 130

    return 0 if ok else 1
