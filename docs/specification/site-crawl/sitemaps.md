# Sitemaps
[Site crawl](README.md) · [System specification](../README.md)

Where a map or crawl finds sitemaps, how it reads them and in which order their URLs are used. `_load_sitemaps` in `orchestrator/site_pipeline.py` finds and fetches them; `parse_sitemap` in `orchestrator/sitemap_policy.py` reads them. The request field `sitemap` selects `include`, `only` or `skip` ([Site map](site-map.md)).

## Flow

1. The candidates are the `Sitemap` lines of the robots file of the effective origin, then `/sitemap.xml` and `/sitemap_index.xml` of that origin.
2. A candidate must be in the effective origin, or on a subdomain when `include_subdomains` is set. It must pass [URL safety](../url-safety/README.md) and the [robots policy](robots-policy.md). The path rules of the [crawl scope](crawl-scope.md) do not apply to the sitemap itself.
3. The document is fetched through Crawl4AI. Its final URL passes the same checks.
4. `parse_sitemap` accepts a `urlset` or a `sitemapindex`, also inside the HTML that the browser's XML viewer adds.
5. The documents of an index are added to the candidates. A sitemap already read in this operation is not read again.
6. Each URL of a `urlset` passes the [crawl scope](crawl-scope.md) at depth 0, with the source `sitemap`.

## Entry order

Entries with a valid `lastmod` come first, newest first. Entries with the same `lastmod`, and then those without one, are ordered by `priority`, highest first and missing ones last, and then by their position in the document. A document with more than `MAX_SITEMAP_ENTRIES` entries keeps the first ones in this order and is counted in `stats.sitemap_truncated`.

- `lastmod` is valid as a date, or as a date and time with a time zone. The URL record returns it unchanged as `modified_at`. It is the site's own claim about a modification and is never used as a publication date.
- `priority` is valid from 0 to 1.

## Limits

- One operation fetches at most `MAX_SITEMAP_DOCUMENTS` sitemaps, failed ones included, and examines at most `MAX_INTERNAL_FANOUT` candidates.
- No further sitemap is fetched once a third of the time of the operation has passed since the first one was started (`SITEMAP_SHARE_OF_TIME`), so that slow sitemaps leave time for the pages. The warning is `sitemap_time_limit_reached`.
- Indexes are followed at most three levels below the first document (`MAX_SITEMAP_DEPTH`).
- A document above `MAX_SITEMAP_BYTES`, with a `DOCTYPE` or an entity declaration, with malformed XML or without a `urlset` or `sitemapindex` element is rejected whole. The byte limit of [Page fetch](../page-fetch/README.md) applies first.
- A sitemap that is refused, fails or is rejected adds a warning that starts with `sitemap_`, and the operation continues.

## Decision

- [Discovery combines sitemaps and links, and search is optional](../../adr/0315-discovery-combines-sitemaps-and-links.md)
- [Sitemap `lastmod` is modification data that is not trusted](../../adr/0316-sitemap-lastmod-is-untrusted-modification-data.md)
