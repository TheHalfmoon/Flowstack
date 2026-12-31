FROM python:3.13.18-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=saas.settings
COPY saas/requirements.txt /srv/requirements.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: -r /srv/requirements.txt \
    && python -m pip check \
    && groupadd -g 10001 flowstack \
    && useradd -u 10001 -g flowstack -M -s /usr/sbin/nologin flowstack \
    && install -d -m 0755 -o 10001 -g 10001 /srv/static
COPY docs/flowstack/deep-rea/mcp-contracts.json /srv/docs/flowstack/deep-rea/mcp-contracts.json
COPY third_party/opencreative/LICENSE /srv/third_party/opencreative/LICENSE
COPY tools/__init__.py tools/economics.py /srv/tools/
COPY *.py /srv/
COPY saas/ /srv/saas/
RUN test -s /srv/saas/medscale.json
COPY deploy/stage.py /srv/deploy/stage.py
USER 10001:10001
ENTRYPOINT ["python", "/srv/deploy/stage.py"]
CMD ["web"]
