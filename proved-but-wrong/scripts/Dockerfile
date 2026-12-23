# From the artifact's folder: docker build -t pb-artifact -f workspaces/proved-but-wrong/scripts/Dockerfile .
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends gawk diffutils patch procps && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir jsonschema==4.26.0
COPY . /artifact
CMD ["/artifact/kick-the-tires.sh"]
