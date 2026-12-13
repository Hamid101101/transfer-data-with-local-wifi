# Transfer data with Wi-Fi

Send files and folders between two machines on the same local network.
One machine runs the receiver, the other runs the sender.

No configuration lives in the code: the receiver address, port, save folder,
chunk size and timeouts are all command-line options, with optional environment
variables as defaults.

## Project layout

```
.
├── send.py              # sender entry point
├── receive.py           # receiver entry point
├── transfer/
│   ├── config.py        # CLI options + environment defaults
│   ├── protocol.py      # shared header/stream protocol
│   ├── progress.py      # tqdm wrapper (works without tqdm too)
│   ├── sender.py        # file/folder sending
│   └── receiver.py      # file receiving and unzip
├── requirements.txt
└── README.md
```

## Setup

Python 3.10 or newer.

```bash
pip install -r requirements.txt
```

`tqdm` is optional; without it transfers still work, just without a progress bar.

## 1. Start the receiver

On the machine that will **receive** files:

```bash
python receive.py
```

It prints the IP addresses to share with the sender. Choose the one on the same
network as the other machine, and open the port in the firewall if needed.

Custom address, port or save folder:

```bash
python receive.py --host 0.0.0.0 --port 5000 --save-dir ~/Downloads/received
```

Useful receiver options:

| Option | Meaning |
| --- | --- |
| `-H, --host` | Address to listen on (default `0.0.0.0`, all interfaces) |
| `-p, --port` | Port to listen on (default `5555`) |
| `-d, --save-dir` | Folder where files are saved (default `received_files`) |
| `--chunk-size` | Bytes read per network read (default `65536`) |
| `--overwrite` | Overwrite same-name files instead of adding `(1)`, `(2)`, … |
| `--no-unzip` | Do not auto-extract received `.zip` archives |
| `--keep-archive` | Keep the `.zip` after it is extracted (default: delete it) |

## 2. Send files

On the machine that will **send** files, use the IP printed by the receiver:

```bash
python send.py path/to/file.txt --host 192.168.1.42
```

Send a **folder** (zipped automatically, extracted by the receiver):

```bash
python send.py path/to/folder --host 192.168.1.42
```

Force zipping a single file:

```bash
python send.py path/to/file.txt --host 192.168.1.42 --zip
```

Custom port, faster/lower-memory chunks, or a longer connect timeout:

```bash
python send.py path/to/folder --host 192.168.1.42 --port 5000 \
    --chunk-size 131072 --timeout 60
```

Useful sender options:

| Option | Meaning |
| --- | --- |
| `-H, --host` | Receiver IP/host (required) |
| `-p, --port` | Receiver port (default `5555`) |
| `--zip` | Zip the path before sending (folders are always zipped) |
| `--keep-zip` | Keep the generated `.zip` next to the original path |
| `--chunk-size` | Bytes read per network write (default `65536`) |
| `--timeout` | Connection timeout in seconds (default `30`) |

## Environment variables

Every option has an environment-variable default, handy for repeat use:
`TRANSFER_HOST`, `TRANSFER_PORT`, `TRANSFER_SAVE_DIR`, `TRANSFER_CHUNK_SIZE`,
`TRANSFER_CONNECT_TIMEOUT`.

Example:

```bash
export TRANSFER_HOST=192.168.1.42
export TRANSFER_PORT=5555

python send.py report.pdf
```

Command-line arguments always win over environment variables.

## Notes

- Both machines must be on the same network, and the receiver port must be
  allowed through its firewall.
- Received names are reduced to a plain file name, so a sender cannot write
  outside the save folder. Zip entries that would escape the save folder are
  skipped.
- Same-name files are saved as `name (1).ext` unless `--overwrite` is used.
- Received `.zip` archives are extracted and then deleted; use
  `--keep-archive` to keep them.
- Stop the receiver with `Ctrl+C`.
