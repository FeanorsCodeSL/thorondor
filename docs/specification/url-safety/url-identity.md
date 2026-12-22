# URL identity
[URL safety](README.md) · [System specification](../README.md)

Which values stand for a URL, how the deduplication key is built, and which capability uses which key. Read this page before you change `orchestrator/url_identity.py` or compare two URLs.

## Roles

`UrlIdentity` in `orchestrator/url_identity.py` names the roles:

| Role | Value | Purpose |
|---|---|---|
| `requested_url` | The URL as submitted | Shows what was asked for |
| `final_url` | The URL reached, without its fragment | Identifies the source document |
| `display_url` | The URL reached, with its fragment | Shown to the caller |
| `safety_target` | Equal to `final_url` | The value that a safety check applies to |
| `dedup_key` | Derived from `final_url` | Decides whether two URLs are the same page |
| `declared_canonical_url` | The canonical URL that the page declares | Information only |

`safety_target` and `dedup_key` are computed, so no caller can set them. A `final_url` with a fragment, and a `display_url` that does not reduce to `final_url`, are rejected with a validation error. A declared canonical URL changes no other role.

`UrlIdentity` and `CacheIdentity` are contracts that only `orchestrator/tests/test_url_identity.py` builds. The service calls the functions of the module directly, as the table under [Which key applies](#which-key-applies) shows.

## Deduplication key

`dedup_key_for(url)` builds the key under the policy version `thorondor.url-dedup.v1`:

1. The fragment is removed and the scheme is written in lower case.
2. The host is written in lower case without a trailing dot. An IP literal takes its standard form, with brackets for IPv6. A name is encoded with the `idna` package (UTS 46, non-transitional).
3. Port `80` of `http` and port `443` of `https` are removed. Another port and the user information stay.
4. The query is split at `&`. A component is removed when its decoded name starts with `utm_`, in any case. The other components keep their text and their order.
5. The path, its parameters and a trailing slash stay as they are.

`www.example.com` and `example.com` have different keys. A host name that the encoder rejects raises `idna.IDNAError`; no other spelling replaces it.

## Which key applies

| Key | Built by | Used for |
|---|---|---|
| Deduplication key | `dedup_key_for` in `orchestrator/url_identity.py` | [Site crawl](../site-crawl/README.md): one frontier record per page, and one stored result or failure per URL of a crawl job |
| Normalized URL | `normalize_url` in `orchestrator/normalize.py` | [Search](../search/README.md): merging the results of the sub-queries, and grouping citations without a `document_id` |
| Cache identity | `conservative_url_identity` in `orchestrator/page_cache.py` | [Page fetch](../page-fetch/README.md): the key of a cached page |
| `document_id` and `evidence_id` | `document_id_for` and `evidence_id_for` in `orchestrator/url_identity.py` | Evidence identity, which [Search](../search/README.md) owns |

The crawl frontier records a URL whose deduplication key cannot be built as `filtered` with the reason `invalid_url`. A crawl job uses the URL itself in that case.

## Decision

- [Keep the roles of a URL separate](../../adr/0508-keep-the-roles-of-a-url-separate.md)
- [Remove only `utm_` parameters from the deduplication key](../../adr/0509-remove-only-utm-parameters-from-the-deduplication-key.md)
- [Treat a declared canonical URL as information only](../../adr/0510-treat-a-declared-canonical-url-as-information-only.md)
- [Encode hosts in the deduplication key with IDNA 2008](../../adr/0511-encode-hosts-in-the-deduplication-key-with-idna-2008.md)
