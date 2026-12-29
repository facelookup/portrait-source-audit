"""Command-line interface for portrait-source-audit."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import List, Optional

from .audit import audit_csv_text, inspect_image_header


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="portrait-source-audit",
        description="Offline image header check and visual-search source link auditor.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_hdr = sub.add_parser("check-header", help="Inspect PNG/JPEG/WebP/GIF header dimensions.")
    p_hdr.add_argument("path", type=Path, help="Path to local image file.")

    p_csv = sub.add_parser("audit-csv", help="Audit visual-search result rows from a CSV file.")
    p_csv.add_argument("path", type=Path, help="Path to CSV file.")

    args = parser.parse_args(argv)
    try:
        if args.command == "check-header":
            data = args.path.read_bytes()
            header = inspect_image_header(data[:65536])
            print(json.dumps(asdict(header)))
            return 0
        if args.command == "audit-csv":
            summary = audit_csv_text(args.path.read_text(encoding="utf-8"))
            print(json.dumps(asdict(summary), indent=2))
            return 0
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
