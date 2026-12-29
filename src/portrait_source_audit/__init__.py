"""Offline portrait image header inspection and visual-search source link auditing.

Maintained by the Face Lookup team (https://facelookup.net/).
"""

from .audit import (
    AuditedMatch,
    BatchSummary,
    ImageHeader,
    SearchMatch,
    audit_csv_text,
    audit_matches,
    classify_match,
    inspect_image_header,
    normalize_public_url,
)

__all__ = [
    "AuditedMatch",
    "BatchSummary",
    "ImageHeader",
    "SearchMatch",
    "audit_csv_text",
    "audit_matches",
    "classify_match",
    "inspect_image_header",
    "normalize_public_url",
]
__version__ = "0.1.0"
