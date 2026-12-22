# Citation metadata
[Search](README.md) · [System specification](../README.md)

Where the title, dates, author, language and canonical URL of a citation come from, and what happens when a page contradicts itself. Read this page before you change a metadata source, its priority or date parsing.

`extract_document_metadata` in `orchestrator/evidence_metadata.py` collects candidates from a page. `_wire_metadata` in `orchestrator/pipeline.py` writes them to `metadata` of the citation; [Agent interface](../agent-interface/README.md) lists the fields.

## Rule

- Each value carries its `source` and a `confidence`. The candidate whose source comes first wins:

  | Field | Sources, first to last |
  |---|---|
  | `title` | `html_title`, `json_ld`, `html_meta`, `page_metadata`, `fetch_title` |
  | `description` | `html_meta`, `json_ld`, `page_metadata` |
  | `published_at` | `json_ld`, `html_meta`, `page_metadata`, `discovery` |
  | `modified_at` | `json_ld`, `html_meta`, `page_metadata` |
  | `author` | `json_ld`, `html_meta`, `page_metadata` |
  | `language` | `html_lang`, `json_ld`, `html_meta`, `page_metadata` |
  | `declared_canonical_url` | `html_canonical`, `page_metadata`, `html_meta`, `json_ld` |

- `page_metadata` is the metadata Crawl4AI returns, `discovery` is SearXNG's publication date, and `fetch_title` is the title of the fetch. Confidence is `high` for the HTML and JSON-LD sources, `medium` for `page_metadata` and `discovery`, and `low` for `fetch_title`.
- When candidates of one field differ, `conflicts` lists all of them.
- A date without a time becomes midnight UTC. A date with a time needs a time zone and becomes UTC. Any other date is dropped, never guessed.
- `published` of a citation is `published_at`. `modified_at` is a separate field and never fills `published`.
- A relative canonical URL is resolved against the final URL of the page. The declared URL is information only: it changes neither the citation's `url` nor the document's identity.

## Limits

- The first 524,288 characters of the HTML are read. A JSON-LD block is cut at 65,536 characters, and a block that is not valid JSON gives no candidates.
- A page gives at most 48 candidates, and at most 8 per field.
- A text value has at most 2,048 bytes and a URL 8,192. An author from JSON-LD or `page_metadata` has at most 512.
- The values are claims of the page. Treat them as untrusted external data.

## Decision

[Citation metadata keeps its source and its conflicts](../../adr/0136-citation-metadata-keeps-its-source-and-conflicts.md)
