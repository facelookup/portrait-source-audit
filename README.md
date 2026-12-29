# portrait-source-audit

Zero-dependency Python library and CLI for inspecting binary portrait image headers (PNG, JPEG, WebP, GIF) and auditing CSV/JSON visual-search result exports.

Maintained by the [Face Lookup](https://facelookup.net/) team to share our offline conventions for pre-checking authorized portrait uploads and separating verifiable public source links from thumbnail-only or unreachable results. All utilities run locally and evaluate technical file and link state only; similarity scores never confirm identity.

## Installation

```sh
pip install portrait-source-audit
```

Requires Python 3.9 or newer, with zero third-party runtime dependencies.

## Quick Start (Python API)

```python
from portrait_source_audit import SearchMatch, audit_matches

rows = [
    SearchMatch(similarity=0.91, source_url="https://example.org/p/1?utm_source=demo", thumbnail_ok=True, http_status=200),
    SearchMatch(similarity=0.83, source_url="https://example.net/a/9", thumbnail_ok=False, http_status=200),
    SearchMatch(similarity=0.74, source_url=None, thumbnail_ok=True, http_status=None),
]

summary = audit_matches(rows)
print(summary.counts, summary.distinct_hosts)
# {'verifiable': 1, 'source_only': 1, 'thumbnail_only': 1, 'unreachable': 0} ['example.net', 'example.org']
```

## CLI Usage

Audit a CSV export (`similarity,source_url,thumbnail_ok,http_status`):

```sh
portrait-source-audit audit-csv results.csv
```

Inspect a local PNG, JPEG, WebP, or GIF image header without decoding full pixels:

```sh
portrait-source-audit check-header portrait.png
```

## Error Handling

Invalid inputs raise `ValueError` rather than producing silent partial output:

- Similarity scores outside `0.0..1.0` or `NaN`
- Non-HTTP(S) schemes (`javascript:`, `file:`, `data:`) or private/local hostnames (`localhost`, `127.0.0.1`, `192.168.*`)
- Truncated or unrecognized image headers

## Running Tests

```sh
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
