# Attach the orchestrator to the egress network

In the local stacks the orchestrator joins the provider network `egress` as well as the internal networks; in the production slice it joins the external application network instead. The security page written with the attachment gave health probes of external services as its purpose, but `/health` contacts no other service, and no source gives another purpose. The reason for this choice was not recorded.

Governs [URL safety](../specification/url-safety/README.md), [Networks](../specification/url-safety/networks.md) and `docker-compose.yml`.
