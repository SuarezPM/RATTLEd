# From the artifact's folder: docker build -t tr-artifact -f workspaces/twinrattle/scripts/Dockerfile .
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates gcc libc6-dev gawk diffutils procps && rm -rf /var/lib/apt/lists/* \
 && curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain 1.98.0
ENV PATH=/root/.cargo/bin:$PATH
COPY . /artifact
CMD ["/artifact/kick-the-tires.sh"]
