"""Unit tests for portrait-source-audit."""

from __future__ import annotations

import json
import struct
import tempfile
import unittest
from pathlib import Path

from portrait_source_audit import (
    SearchMatch,
    audit_csv_text,
    audit_matches,
    classify_match,
    inspect_image_header,
    normalize_public_url,
)
from portrait_source_audit.cli import main as cli_main


def _png_header(w: int, h: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h)


def _jpeg_header(w: int, h: int) -> bytes:
    return b"\xff\xd8\xff\xc0\x00\x0b\x08" + struct.pack(">HH", h, w) + b"\x03\x01\x11\x00"


def _gif_header(w: int, h: int) -> bytes:
    return b"GIF89a" + struct.pack("<HH", w, h)


def _webp_vp8x(w: int, h: int) -> bytes:
    return (
        b"RIFF\x1e\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00"
        + (w - 1).to_bytes(3, "little")
        + (h - 1).to_bytes(3, "little")
    )


class TestImageHeaders(unittest.TestCase):
    def test_valid_formats(self) -> None:
        self.assertEqual(inspect_image_header(_png_header(900, 1100)), inspect_image_header(_png_header(900, 1100)))
        self.assertEqual(inspect_image_header(_png_header(900, 1100)).format, "png")
        self.assertEqual(inspect_image_header(_jpeg_header(800, 1200)).width, 800)
        self.assertEqual(inspect_image_header(_gif_header(400, 400)).height, 400)
        webp = inspect_image_header(_webp_vp8x(640, 480))
        self.assertEqual((webp.format, webp.width, webp.height), ("webp", 640, 480))

    def test_invalid_headers(self) -> None:
        for bad in (b"", b"hello", _png_header(100, 100)[:10], b"\xff\xd8\xff\xc0\x00", b"GIF89a\x01"):
            with self.assertRaises(ValueError):
                inspect_image_header(bad)


class TestUrlAndAudit(unittest.TestCase):
    def test_normalize_strips_tracking_and_rejects_private(self) -> None:
        url, host = normalize_public_url("https://Example.ORG/p/12?utm_source=x&id=7&ref=abc")
        self.assertEqual(url, "https://example.org/p/12?id=7")
        self.assertEqual(host, "example.org")

        for bad in ("", "javascript:alert(1)", "http://localhost:8000/a", "http://127.0.0.1/x", "http://192.168.1.5/y"):
            with self.assertRaises(ValueError):
                normalize_public_url(bad)

    def test_audit_batch_and_csv(self) -> None:
        csv_body = (
            "similarity,source_url,thumbnail_ok,http_status\n"
            "0.91,https://example.org/post/1?utm_medium=test,true,200\n"
            "0.84,https://news.example.net/item/9,false,200\n"
            "0.75,,true,\n"
            "0.62,https://dead.example.com/404,true,404\n"
        )
        summary = audit_csv_text(csv_body)
        self.assertEqual(summary.total, 4)
        self.assertEqual(
            summary.counts,
            {"verifiable": 1, "source_only": 1, "thumbnail_only": 1, "unreachable": 1},
        )
        self.assertEqual(summary.distinct_hosts, ["example.org", "news.example.net"])

    def test_invalid_similarity_and_status(self) -> None:
        with self.assertRaises(ValueError):
            classify_match(SearchMatch(similarity=1.2, source_url="https://example.org/"))
        with self.assertRaises(ValueError):
            classify_match(SearchMatch(similarity=0.5, source_url="https://example.org/", http_status=999))
        with self.assertRaises(ValueError):
            audit_csv_text("bad_col\n1\n")

    def test_cli_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_png = Path(tmp) / "sample.png"
            p_png.write_bytes(_png_header(640, 480))
            self.assertEqual(cli_main(["check-header", str(p_png)]), 0)

            p_bad = Path(tmp) / "bad.bin"
            p_bad.write_bytes(b"not-an-image")
            self.assertEqual(cli_main(["check-header", str(p_bad)]), 2)

            p_csv = Path(tmp) / "rows.csv"
            p_csv.write_text("similarity,source_url,thumbnail_ok,http_status\n0.9,https://example.org/,true,200\n", encoding="utf-8")
            self.assertEqual(cli_main(["audit-csv", str(p_csv)]), 0)


if __name__ == "__main__":
    unittest.main()
