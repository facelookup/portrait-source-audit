"""Core offline audit and image header utilities for portrait-source-audit."""

from __future__ import annotations

import csv
import io
import ipaddress
import math
import struct
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = frozenset(
    {
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "fbclid",
        "gclid",
        "ref",
    }
)


@dataclass(frozen=True)
class ImageHeader:
    """Image dimensions and format parsed from a binary file header."""

    format: str
    width: int
    height: int


@dataclass(frozen=True)
class SearchMatch:
    """One visual-search candidate row prior to link state auditing."""

    similarity: float
    source_url: Optional[str] = None
    thumbnail_ok: bool = True
    http_status: Optional[int] = None


@dataclass(frozen=True)
class AuditedMatch:
    """Normalized visual-search result with explicit review state."""

    state: str
    similarity: float
    normalized_url: Optional[str]
    host: Optional[str]
    note: str


@dataclass(frozen=True)
class BatchSummary:
    """Aggregated counts and deduplicated public hosts across audited matches."""

    total: int
    counts: Dict[str, int]
    distinct_hosts: List[str]
    matches: List[AuditedMatch]


def inspect_image_header(data: bytes) -> ImageHeader:
    """Parse format and pixel dimensions from PNG, JPEG, WebP, or GIF header bytes.

    Raises ValueError for empty, truncated, corrupt, or unsupported buffers.
    """
    if not data:
        raise ValueError("image byte buffer is empty")

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        if len(data) < 24 or data[12:16] != b"IHDR":
            raise ValueError("truncated PNG header")
        width, height = struct.unpack(">II", data[16:24])
        if width <= 0 or height <= 0:
            raise ValueError("PNG dimensions must be positive")
        return ImageHeader(format="png", width=width, height=height)

    if data.startswith((b"GIF87a", b"GIF89a")):
        if len(data) < 10:
            raise ValueError("truncated GIF header")
        width, height = struct.unpack("<HH", data[6:10])
        if width <= 0 or height <= 0:
            raise ValueError("GIF dimensions must be positive")
        return ImageHeader(format="gif", width=width, height=height)

    if len(data) >= 4 and data[:4] == b"RIFF":
        if len(data) < 16 or data[8:12] != b"WEBP":
            raise ValueError("truncated WebP header")
        chunk = data[12:16]
        if chunk == b"VP8X":
            if len(data) < 30:
                raise ValueError("truncated WebP VP8X header")
            w = int.from_bytes(data[24:27], "little") + 1
            h = int.from_bytes(data[27:30], "little") + 1
            return ImageHeader(format="webp", width=w, height=h)
        if chunk == b"VP8 ":
            if len(data) < 30 or data[23:26] != b"\x9d\x01\x2a":
                raise ValueError("truncated WebP VP8 header")
            w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            if w <= 0 or h <= 0:
                raise ValueError("WebP VP8 dimensions must be positive")
            return ImageHeader(format="webp", width=w, height=h)
        if chunk == b"VP8L":
            if len(data) < 25 or data[20] != 0x2F:
                raise ValueError("truncated WebP VP8L header")
            bits = struct.unpack("<I", data[21:25])[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return ImageHeader(format="webp", width=w, height=h)
        raise ValueError("unsupported WebP chunk")

    if len(data) >= 2 and data[:2] == b"\xff\xd8":
        i = 2
        while i + 1 < len(data):
            if data[i] != 0xFF:
                raise ValueError("corrupt JPEG marker stream")
            while i < len(data) and data[i] == 0xFF:
                i += 1
            if i >= len(data):
                break
            marker = data[i]
            i += 1
            if marker in (0xD9, 0xDA):
                break
            if (0xD0 <= marker <= 0xD8) or marker == 0x01:
                continue
            if i + 2 > len(data):
                raise ValueError("truncated JPEG segment")
            seg_len = struct.unpack(">H", data[i : i + 2])[0]
            if seg_len < 2 or i + seg_len > len(data):
                raise ValueError("truncated JPEG segment length")
            if marker in {
                0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
            }:
                if seg_len < 7:
                    raise ValueError("truncated JPEG SOF segment")
                height, width = struct.unpack(">HH", data[i + 3 : i + 7])
                if width <= 0 or height <= 0:
                    raise ValueError("JPEG dimensions must be positive")
                return ImageHeader(format="jpeg", width=width, height=height)
            i += seg_len
        raise ValueError("truncated JPEG header without SOF marker")

    raise ValueError("unsupported or unrecognized image signature")


def _is_private_or_local_host(host: str) -> bool:
    h = host.lower().strip(".")
    if not h or h == "localhost" or h.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(h)
        return not ip.is_global
    except ValueError:
        return "." not in h


def normalize_public_url(raw_url: str) -> Tuple[str, str]:
    """Validate and normalize a public HTTP(S) URL, stripping common tracking params."""
    trimmed = raw_url.strip()
    if not trimmed:
        raise ValueError("URL must not be empty")
    parsed = urlsplit(trimmed)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValueError("only http and https URLs are supported")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("URL must include a hostname")
    if _is_private_or_local_host(host):
        raise ValueError("private or local hosts are not public web sources")

    port = parsed.port
    default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc = host if (port is None or default_port) else f"{host}:{port}"
    kept_params = [
        (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS
    ]
    clean_query = urlencode(kept_params)
    path = parsed.path or "/"
    normalized = urlunsplit((scheme, netloc, path, clean_query, ""))
    return normalized, host


def classify_match(match: SearchMatch) -> AuditedMatch:
    """Classify one SearchMatch into verifiable, source_only, thumbnail_only, or unreachable."""
    if math.isnan(match.similarity) or math.isinf(match.similarity) or not (0.0 <= match.similarity <= 1.0):
        raise ValueError("similarity must be finite and between 0.0 and 1.0")
    if match.http_status is not None and not (100 <= match.http_status <= 599):
        raise ValueError("http_status must be between 100 and 599")

    raw_url = (match.source_url or "").strip()
    if not raw_url:
        if match.thumbnail_ok:
            return AuditedMatch(
                state="thumbnail_only",
                similarity=match.similarity,
                normalized_url=None,
                host=None,
                note="no source URL available; thumbnail alone does not verify page context",
            )
        return AuditedMatch(
            state="unreachable",
            similarity=match.similarity,
            normalized_url=None,
            host=None,
            note="neither thumbnail nor source URL is available",
        )

    normalized, host = normalize_public_url(raw_url)
    if match.http_status is not None and match.http_status >= 400:
        return AuditedMatch(
            state="unreachable",
            similarity=match.similarity,
            normalized_url=normalized,
            host=host,
            note=f"source URL returned HTTP {match.http_status}",
        )

    if match.thumbnail_ok:
        return AuditedMatch(
            state="verifiable",
            similarity=match.similarity,
            normalized_url=normalized,
            host=host,
            note="public source URL available for manual context inspection",
        )
    return AuditedMatch(
        state="source_only",
        similarity=match.similarity,
        normalized_url=normalized,
        host=host,
        note="thumbnail unavailable; inspect public source URL directly",
    )


def audit_matches(matches: Iterable[SearchMatch]) -> BatchSummary:
    """Audit an iterable of SearchMatch rows into state counts and distinct hosts."""
    audited = [classify_match(m) for m in matches]
    counts = {
        "verifiable": 0,
        "source_only": 0,
        "thumbnail_only": 0,
        "unreachable": 0,
    }
    hosts = set()
    for item in audited:
        counts[item.state] += 1
        if item.host and item.state in ("verifiable", "source_only"):
            hosts.add(item.host)
    return BatchSummary(
        total=len(audited),
        counts=counts,
        distinct_hosts=sorted(hosts),
        matches=audited,
    )


def audit_csv_text(csv_text: str) -> BatchSummary:
    """Parse CSV text with columns similarity,source_url,thumbnail_ok,http_status and audit rows."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames or "similarity" not in reader.fieldnames:
        raise ValueError("CSV must contain at least a 'similarity' header column")

    parsed: List[SearchMatch] = []
    for row in reader:
        sim = float(row["similarity"])
        url = row.get("source_url") or None
        thumb_raw = (row.get("thumbnail_ok") or "true").strip().lower()
        thumb_ok = thumb_raw not in ("false", "0", "no")
        status_raw = (row.get("http_status") or "").strip()
        status = int(status_raw) if status_raw else None
        parsed.append(SearchMatch(similarity=sim, source_url=url, thumbnail_ok=thumb_ok, http_status=status))
    return audit_matches(parsed)
