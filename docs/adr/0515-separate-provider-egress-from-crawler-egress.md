# Separate provider egress from crawler egress

SearXNG must reach its search engines directly, while the crawler reaches target sites. SearXNG therefore joins a provider network, `egress` in the local stacks and `thorondor-egress` in the production slice, and never the network of the crawler. One blanket network rule for every service with outbound traffic was rejected; the role of each service decides its networks.

Governs [URL safety](../specification/url-safety/README.md), [Networks](../specification/url-safety/networks.md), `docker-compose.yml` and `docker-compose.production.yml`.
