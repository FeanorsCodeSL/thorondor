# Robots policy
[Site crawl](README.md) · [System specification](../README.md)

How a map or crawl reads, matches and keeps `robots.txt`. `orchestrator/robots_policy.py` implements it. The standard is [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309); this page states what the parser does.

## Flow

1. The first URL of an origin causes one request for `<origin>/robots.txt` through Crawl4AI with `FetchIdentity.SITE_CRAWLER` and `check_robots_txt=False`, unless the process holds a valid snapshot of that origin. A robots URL that [URL safety](../url-safety/README.md) refuses is not requested, and the snapshot is `unreachable`.
2. `robots_text` takes the text of the `<pre>` element when a `text/plain` file comes back wrapped in HTML by the browser.
3. `RobotsSnapshot.from_http` sets the state of the snapshot from the HTTP status and the text that the fetch returned:

   | Status | State | Effect |
   |---|---|---|
   | 4xx | `unavailable` | Every URL of the origin is allowed |
   | 3xx, 5xx, or none and no page | `unreachable` | Every URL of the origin is refused |
   | Any other, and the fetch ended as `content_too_large`, `challenge` or `upstream_failure` | `unreachable` | Every URL of the origin is refused |
   | Any other, with a returned text above `MAX_ROBOTS_BYTES` | `unreachable` | Every URL of the origin is refused |
   | Any other | `available` | The rules of the file apply. An empty file allows every URL |

4. `RobotsSnapshot.allows` decides each URL of the origin. The final URL of a page is checked with the snapshot of its own origin.

## Rules

- The policy uses the groups whose `User-agent` equals `CRAWLER_ROBOTS_USER_AGENT`, without regard to case. A partial match does not count. If no group matches, it uses the `*` groups. Several matching groups are merged.
- `Allow` and `Disallow` patterns match the path and query from their start. `*` matches any text, and a final `$` matches the end.
- The longest matching pattern wins, `*` and `$` not counted. On a tie, `Allow` wins. A URL without a matching pattern is allowed.
- A percent-encoded letter, digit, `-`, `.`, `_` or `~` equals its plain form, and a non-ASCII character equals its encoded UTF-8 form. Another encoded character, such as `%2F`, differs from its plain form.
- Empty `Allow` and `Disallow` values, unknown fields and lines without `:` are ignored.
- `Crawl-delay` accepts 0 to 86,400 seconds, and the largest value of the used groups applies ([Politeness](politeness.md)).
- `Sitemap` lines are read from the whole file, whichever group they stand in ([Sitemaps](sitemaps.md)).

## Snapshot lifetime

A snapshot lives in the memory of the process for `ROBOTS_CACHE_TTL_S` from its request, or for at most 60 seconds when it is `unreachable`. Reading it does not extend its life. One operation uses one snapshot per origin from start to end, and `stats.robots_source` tells whether the snapshot of the effective origin came from `network` or `cache`.

## Limits

- One operation requests at most `MAX_INTERNAL_FANOUT` robots files. The URLs of further origins are refused, with the warning `robots_document_limit_reached`.
- The policy applies to every map and crawl. It does not apply to a [requested page](../page-fetch/crawl4ai-client.md#identities), which a known-URL fetch or a search opens.
- `CRAWL_RESPECT_ROBOTS_TXT` does not change this policy. It adds a check in Crawl4AI to page and sitemap requests of a map or crawl: with `true`, Crawl4AI refuses a forbidden page before it opens it. Requests for `/robots.txt` itself send `check_robots_txt` `false` while keeping `CRAWLER_USER_AGENT`, so Crawl4AI does not run a robots check against `robots.txt`.
- The seed page is requested before the robots file, because its final URL decides which origin applies. A seed that Crawl4AI or the policy refuses ends the operation as `robots_refused`, and the page is not returned. Only with `CRAWL_RESPECT_ROBOTS_TXT` `false` is a forbidden seed opened first.

## Decision

- [The robots policy is first-party and refuses an unreachable origin](../../adr/0317-first-party-robots-policy.md)
- [An unreachable robots snapshot lasts at most 60 seconds](../../adr/0318-unreachable-robots-snapshots-last-sixty-seconds.md)
- [A requested page and a site crawler have two identities](../../adr/0238-a-requested-page-and-a-site-crawler-have-two-identities.md)
