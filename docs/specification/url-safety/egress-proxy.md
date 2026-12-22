# Egress proxy
[URL safety](README.md) · [System specification](../README.md)

What the forward proxy in `ssrf-proxy/` does and where it runs. Read this page before you change `ssrf-proxy/proxy.py`, its image or its service.

The proxy accepts HTTP `CONNECT` and plain HTTP requests, applies an address rule to the target and connects to the address that it checked. It runs as `egress-proxy` in the local stacks and as `thorondor-egress-proxy` in the production slice; [Networks](networks.md) lists its networks. No service is configured to use it: no Compose file names it in a proxy variable, a URL or a dependency. Requests to target sites go through Crawl4AI, not through this proxy.

## Flow

1. The proxy reads the request head, up to `PROXY_MAX_HEADER_BYTES`.
2. It takes the target from `CONNECT <host>:<port>`, from an absolute `http` URL, or from the path and the `Host` header. A `CONNECT` target without a numeric port, a URL with another scheme and a request without a host get `400 Bad Request`.
3. It resolves the host and checks every address. The rule is the one of the [address policy](address-policy.md#address-rule), with the values of the `PROXY_*` variables. A blocked address or a failed lookup gets `403 Forbidden`, and the log gets a warning with the host and the port.
4. It connects to the first address of the checked answer, without a second lookup.
5. For `CONNECT` it answers `200 Connection Established` and relays bytes both ways. For plain HTTP it sends the request with the path in place of the URL and without the `Proxy-Connection` header, and relays the answer.

Any other failure, such as a request head over the limit or a target that does not accept the connection, closes the client connection without an HTTP answer and writes a warning with the exception class.

## Limits

- `ssrf-proxy/proxy.py` holds its own copy of the address rule. A change to `orchestrator/url_safety.py` does not change the proxy.
- Each of the eleven `PROXY_*` variables needs a valid value, or the process stops at start. [Deployment](../deployment/README.md) owns their defaults and validation.
- The proxy has no health route, and its service has no health check.

## Decision

- [Keep the egress proxy in every stack](../../adr/0517-keep-the-egress-proxy-in-every-stack.md)
- [Let Crawl4AI's own proxy make the target connections](../../adr/0512-let-crawl4ai-make-the-target-connections.md)
