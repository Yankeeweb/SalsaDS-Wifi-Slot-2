#!/usr/bin/env python3
"""SalsaDS UDP echo server v1 (2026-12-30).

Windows/PC-side helper for the planned PS3 UDP external-connectivity test.
It binds to all IPv4 interfaces and echoes each received datagram unchanged.
No third-party Python packages are required.

Run:
    py -3 SalsaDS-UDP-Echo-Server-v1-20261230.py
    py -3 SalsaDS-UDP-Echo-Server-v1-20261230.py --port 45678

Windows Firewall (PowerShell as Administrator, if inbound UDP is blocked):
    New-NetFirewallRule -DisplayName "SalsaDS UDP Echo 45678" `
      -Direction Inbound -Protocol UDP -LocalPort 45678 -Action Allow

The PS3 test must target the PC's LAN IPv4 address, not 127.0.0.1.
Find that address with: ipconfig
"""

from __future__ import annotations

import argparse
import hashlib
import socket
import sys
from datetime import datetime, timezone


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Receive and echo UDP datagrams unchanged for SalsaDS testing."
    )
    parser.add_argument("--host", default="0.0.0.0",
                        help="IPv4 bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=45678,
                        help="UDP port (default: 45678)")
    parser.add_argument("--max-bytes", type=int, default=65507,
                        help="maximum datagram size to receive (default: 65507)")
    parser.add_argument("--once", action="store_true",
                        help="exit after the first datagram")
    args = parser.parse_args()

    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not 1 <= args.max_bytes <= 65507:
        parser.error("--max-bytes must be between 1 and 65507")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind((args.host, args.port))
    except OSError as exc:
        print(f"[{utc_now()}] BIND_FAIL {exc}", file=sys.stderr, flush=True)
        sock.close()
        return 2

    print(f"[{utc_now()}] READY UDP {args.host}:{args.port}", flush=True)
    print("Waiting for datagrams; Ctrl+C stops the server.", flush=True)

    count = 0
    try:
        while True:
            payload, peer = sock.recvfrom(args.max_bytes)
            count += 1
            digest = hashlib.sha256(payload).hexdigest()
            preview = repr(payload[:48])
            print(
                f"[{utc_now()}] RX #{count} peer={peer[0]}:{peer[1]} "
                f"bytes={len(payload)} sha256={digest} preview={preview}",
                flush=True,
            )
            try:
                sent = sock.sendto(payload, peer)
                print(
                    f"[{utc_now()}] TX #{count} peer={peer[0]}:{peer[1]} "
                    f"bytes={sent} exact={'YES' if sent == len(payload) else 'NO'}",
                    flush=True,
                )
            except OSError as exc:
                print(f"[{utc_now()}] TX_FAIL #{count} {exc}",
                      file=sys.stderr, flush=True)
            if args.once:
                break
    except KeyboardInterrupt:
        print(f"\n[{utc_now()}] STOP packets={count}", flush=True)
    finally:
        sock.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
