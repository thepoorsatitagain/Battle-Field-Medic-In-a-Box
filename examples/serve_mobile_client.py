#!/usr/bin/env python3
"""Serve the standalone mobile client directory for local or LAN demos."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the mobile client directory.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host, e.g. 0.0.0.0 for LAN access")
    parser.add_argument("--port", type=int, default=4173, help="Bind port")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1] / "mobile_client"
    handler = partial(SimpleHTTPRequestHandler, directory=str(root))
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Serving {root} on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
