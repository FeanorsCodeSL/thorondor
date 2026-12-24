FROM python@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY orchestrator/requirements.lock ./requirements.lock
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore -r requirements.lock \
    && python -m pip uninstall --yes --disable-pip-version-check --root-user-action=ignore pip \
    && rm -rf \
        /usr/local/bin/pip* \
        /usr/local/lib/python*/site-packages/pip* \
        /usr/local/lib/python*/ensurepip \
        /root/.cache/pip \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser \
    && install -d -o appuser -g appuser /var/lib/thorondor
COPY --chown=appuser:appuser --chmod=0555 \
    orchestrator/__init__.py \
    orchestrator/app.py \
    orchestrator/assembly.py \
    orchestrator/content_dedup.py \
    orchestrator/crawl_policy.py \
    orchestrator/discovery_check.py \
    orchestrator/discovery_stage.py \
    orchestrator/evidence_metadata.py \
    orchestrator/evidence_quality.py \
    orchestrator/fetch_pipeline.py \
    orchestrator/interfaces.py \
    orchestrator/markdown_cleaner.py \
    orchestrator/mcp_server.py \
    orchestrator/merge.py \
    orchestrator/models.py \
    orchestrator/normalize.py \
    orchestrator/observability.py \
    orchestrator/outcome_codes.py \
    orchestrator/page_html.py \
    orchestrator/pipeline.py \
    orchestrator/pipeline_seams.py \
    orchestrator/politeness.py \
    orchestrator/prefilter.py \
    orchestrator/resource_policy.py \
    orchestrator/robots_policy.py \
    orchestrator/selection.py \
    orchestrator/settings.py \
    orchestrator/site_addresses.py \
    orchestrator/site_pipeline.py \
    orchestrator/sitemap_policy.py \
    orchestrator/source_schedule.py \
    orchestrator/text_tokens.py \
    orchestrator/types.py \
    orchestrator/url_identity.py \
    orchestrator/url_safety.py \
    ./orchestrator/
COPY --chown=appuser:appuser --chmod=0555 orchestrator/chunking/*.py ./orchestrator/chunking/
COPY --chown=appuser:appuser --chmod=0555 orchestrator/clients/*.py ./orchestrator/clients/
COPY --chown=appuser:appuser --chmod=0444 thorondor_contracts.py ./thorondor_contracts.py
COPY --chown=root:root --chmod=0444 thorondor_mcp.py ./thorondor_mcp.py
COPY --chown=root:root --chmod=0555 thorondor_cli/__init__.py thorondor_cli/mcp_proxy.py ./thorondor_cli/

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8080/health').status==200 else 1)"

USER appuser
CMD ["uvicorn", "orchestrator.app:app", "--host", "0.0.0.0", "--port", "8080"]
