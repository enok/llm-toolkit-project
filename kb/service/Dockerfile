# Base image pinned by digest (multi-arch index of python:3.12-slim); bump tag and digest together.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

# Hash-locked dependencies; the header of requirements.lock has the command that regenerates it.
# The security gate audits this file; a RUN line with inline pins is invisible to dependency scanners.
COPY requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock && rm /tmp/requirements.lock

WORKDIR /app
COPY kb_core.py job_lock.py store.py ingest.py service.py /app/

# Unprivileged runtime user. Compose and kb.py run the container as the host user
# (KB_UID/KB_GID) on Linux and macOS so bind-mounted data stays writable; 10001 is the fallback.
# HOME and its cache must work for any of those uids, not only 10001 (a 0700 home made every
# search fail with PermissionError on the embedding-model cache), hence sticky world-writable dirs.
RUN useradd --system --uid 10001 --user-group --no-create-home --home-dir /home/kb kb \
    && mkdir -p /home/kb/.cache/chroma /state \
    && chown -R 10001:10001 /home/kb /state \
    && chmod 1777 /home/kb /home/kb/.cache /home/kb/.cache/chroma /state

ENV HOME=/home/kb \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ANONYMIZED_TELEMETRY=False

USER 10001:10001

EXPOSE 8011
ENTRYPOINT ["python"]
CMD ["service.py"]
