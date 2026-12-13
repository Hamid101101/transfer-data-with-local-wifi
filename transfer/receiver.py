"""Receiving side: listen for incoming files and optionally extract archives."""

from __future__ import annotations

import socket
import zipfile
from pathlib import Path

from .config import receiver_parser
from .progress import tqdm
from .protocol import (
    ProtocolError,
    human_size,
    local_ip_addresses,
    recv_header,
)


def _safe_filename(raw: object) -> str:
    """Reduce a peer-supplied name to a plain file name (no directories)."""
    if not isinstance(raw, str) or not raw.strip():
        raise ProtocolError("Missing file name in header")

    cleaned = raw.replace("\x00", "").replace("\\", "/")
    name = Path(cleaned).name
    if name in {"", ".", ".."}:
        raise ProtocolError(f"Unsafe file name: {raw!r}")
    return name


def _destination(save_dir: Path, name: str, overwrite: bool) -> Path:
    """Pick the output path, numbering duplicates unless overwriting."""
    destination = save_dir / name
    if overwrite or not destination.exists():
        return destination

    stem, suffix = destination.stem, destination.suffix
    counter = 1
    while True:
        candidate = save_dir / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def unzip_file(zip_path: Path, extract_to: Path) -> Path | None:
    """Extract an archive, skipping entries that would escape ``extract_to``."""
    zip_path = Path(zip_path)
    extract_to = Path(extract_to)

    print(f"\n📦 Unzipping: {zip_path.name}")
    try:
        extract_to.mkdir(parents=True, exist_ok=True)
        root = extract_to.resolve()
        extracted = 0

        with zipfile.ZipFile(zip_path) as archive:
            for member in archive.infolist():
                target = (root / member.filename).resolve()
                if not target.is_relative_to(root):
                    print(f"⚠ Skipping unsafe entry: {member.filename}")
                    continue
                archive.extract(member, root)
                extracted += 1

    except (OSError, zipfile.BadZipFile) as exc:
        print(f"❌ Unzip error: {exc}")
        return None

    print(f"✓ Extracted {extracted} entries to: {extract_to}")
    return extract_to


def receive_one(
    client: socket.socket,
    save_dir: Path,
    *,
    chunk_size: int,
    overwrite: bool,
    auto_unzip: bool,
    keep_archive: bool,
) -> Path | None:
    """Receive a single file from an accepted client connection."""
    header = recv_header(client)

    name = _safe_filename(header.get("name"))
    size = header.get("size")
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise ProtocolError("Header has no valid file size")

    destination = _destination(save_dir, name, overwrite)
    print(f"📥 Receiving: {name} ({human_size(size)})")
    if destination.name != name:
        print(f"   Saving as: {destination.name}")
    print()

    received = 0
    try:
        with destination.open("wb") as target:
            with tqdm(
                total=size,
                unit="B",
                unit_scale=True,
                desc="Receiving",
            ) as progress:
                while received < size:
                    data = client.recv(min(chunk_size, size - received))
                    if not data:
                        raise ConnectionError(
                            "Connection closed before the transfer finished"
                        )
                    target.write(data)
                    received += len(data)
                    progress.update(len(data))
    except BaseException:
        destination.unlink(missing_ok=True)
        raise

    print(f"\n✓ File saved: {destination}")

    if auto_unzip and destination.suffix.lower() == ".zip":
        extracted = unzip_file(destination, save_dir)
        if extracted is not None and not keep_archive:
            destination.unlink()
            print(f"🗑  Archive removed: {destination.name}")

    return destination


def _print_banner(host: str, port: int, save_dir: Path, chunk_size: int) -> None:
    print("=" * 50)
    print("🎧 FILE RECEIVER")
    print("=" * 50)

    if host in {"0.0.0.0", ""}:
        addresses = local_ip_addresses()
        if addresses:
            print("Share one of these IPs with the sender:")
            for address in addresses:
                print(f"  {address}")
        else:
            print("Could not detect a local IP. Use `ip addr` / `ipconfig`.")
    else:
        print(f"Listening address: {host}")

    print(f"Port           : {port}")
    print(f"Save directory : {save_dir.resolve()}")
    print(f"Chunk size     : {chunk_size} bytes")
    print("=" * 50)
    print("\nWaiting for connections... (Ctrl+C to stop)\n")


def serve(
    host: str,
    port: int,
    save_dir: Path,
    *,
    chunk_size: int,
    overwrite: bool,
    auto_unzip: bool,
    keep_archive: bool,
) -> int:
    save_dir = Path(save_dir).expanduser()
    try:
        save_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SystemExit(f"❌ Cannot create save directory {save_dir}: {exc}") from exc

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server.bind((host, port))
            server.listen(5)
        except OSError as exc:
            raise SystemExit(f"❌ Cannot listen on {host}:{port}: {exc}") from exc

        _print_banner(host, port, save_dir, chunk_size)

        try:
            while True:
                client, address = server.accept()
                with client:
                    print(f"✓ Connection from {address[0]}:{address[1]}")
                    try:
                        receive_one(
                            client,
                            save_dir,
                            chunk_size=chunk_size,
                            overwrite=overwrite,
                            auto_unzip=auto_unzip,
                            keep_archive=keep_archive,
                        )
                    except ProtocolError as exc:
                        print(f"❌ Protocol error: {exc}")
                    except (ConnectionError, OSError) as exc:
                        print(f"❌ Transfer error: {exc}")
                    finally:
                        print("Connection closed\n")
        except KeyboardInterrupt:
            print("\n👋 Receiver stopped.")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = receiver_parser()
    args = parser.parse_args(argv)

    try:
        return serve(
            args.host,
            args.port,
            args.save_dir,
            chunk_size=args.chunk_size,
            overwrite=args.overwrite,
            auto_unzip=not args.no_unzip,
            keep_archive=args.keep_archive,
        )
    except KeyboardInterrupt:
        print("\n👋 Receiver stopped.")
        return 130
