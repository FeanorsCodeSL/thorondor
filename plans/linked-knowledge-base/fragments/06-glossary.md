# Glossary terms of URL safety

Terms for the `### URL safety and networks` group under `## Language` of `GLOSSARY.md`.

**Address policy**:
The configured rule that decides from the IP addresses of a host whether the orchestrator sends a URL to the crawler.
_Avoid_: SSRF filter, firewall (a network device), blocklist (the operator's list of hosts)

**Blocked category**:
A class of IP addresses, such as loopback or private, that the address policy refuses.
_Avoid_: blocked range (a list of networks)

**Special address**:
A single IP address, such as the one of a cloud metadata service, that the address policy refuses whatever its category.
_Avoid_: special IP

**Domain list**:
A list of hosts, set by the operator or by a search request, that permits or blocks each host and its subdomains.
_Avoid_: domain policy, address policy (the rule about IP addresses)

**Final URL**:
The URL that the crawler reports for a page after redirects.
_Avoid_: canonical URL (what a page declares about itself), effective URL

**Deduplication key**:
The normalized form of a URL that decides whether two URLs are the same page of a site crawl.
_Avoid_: cache key (the key of a stored page), normalized URL (the form that search merges by)

**Declared canonical URL**:
The address that a page names as its canonical one. It is information about the page and is never followed.
_Avoid_: canonical URL, final URL (where the fetch ended)

**Control network**:
The internal network over which only the orchestrator reaches the crawler's API.
_Avoid_: internal network (the network that the other services share)

**Crawler egress**:
The crawler's own route to target sites, on a network that no other service joins.
_Avoid_: outbound-only network, provider egress (the route of the other services)

**Provider egress**:
The outbound route of the services that do not crawl, such as the search engine queries of SearXNG.
_Avoid_: crawler egress

**Egress proxy**:
The forward proxy in `ssrf-proxy/`. It runs in every stack, and no service is configured to use it.
_Avoid_: retained proxy, SSRF proxy, Crawl4AI's own proxy (part of the crawler image)
