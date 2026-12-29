portrait-source-audit
=====================

Offline Python library and CLI for inspecting PNG, JPEG, WebP, and GIF binary
headers and auditing public source links returned by visual or reverse face
search tools.

Maintained by the `Face Lookup <https://facelookup.net/>`_ team to document
offline input readiness checks and explicit result-state classification for
authorized portrait searches. These utilities evaluate technical file structure
and link availability only; similarity scores do not verify identity.

Installation
------------

.. code-block:: sh

   pip install portrait-source-audit

Requires Python 3.9+ and has zero third-party runtime dependencies.

Quick Start
-----------

.. code-block:: python

   from portrait_source_audit import SearchMatch, audit_matches

   rows = [
       SearchMatch(
           similarity=0.91,
           source_url="https://example.org/p/1?utm_source=demo",
           thumbnail_ok=True,
           http_status=200,
       ),
       SearchMatch(
           similarity=0.83,
           source_url="https://example.net/a/9",
           thumbnail_ok=False,
           http_status=200,
       ),
       SearchMatch(
           similarity=0.74,
           source_url=None,
           thumbnail_ok=True,
           http_status=None,
       ),
   ]

   summary = audit_matches(rows)
   print(summary.counts)
   # {'verifiable': 1, 'source_only': 1, 'thumbnail_only': 1, 'unreachable': 0}

Result States
-------------

* ``verifiable`` — Both thumbnail and a normalized public HTTP(S) source URL are available.
* ``source_only`` — Thumbnail failed to load, but a valid public source URL remains inspectable.
* ``thumbnail_only`` — Thumbnail exists without any usable public source URL.
* ``unreachable`` — Source URL returned HTTP 4xx/5xx or neither thumbnail nor URL is available.

CLI Reference
-------------

Check an image header without decoding full pixels:

.. code-block:: sh

   portrait-source-audit check-header portrait.png

Audit a CSV export (``similarity,source_url,thumbnail_ok,http_status``):

.. code-block:: sh

   portrait-source-audit audit-csv results.csv

Source & License
----------------

* Source repository: `github.com/facelookup/portrait-source-audit <https://github.com/facelookup/portrait-source-audit>`_
* Homepage: `Face Lookup <https://facelookup.net/>`_
* License: MIT
