# Base image pinned by digest (multi-arch index of python:3.12-slim); bump tag and digest together.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

# Hash-locked dependencies (requirements.in -> requirements.lock, see the header of requirements.in).
# The security gate audits this file; a RUN line with inline pins is invisible to dependency scanners.
COPY requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock && rm /tmp/requirements.lock

WORKDIR /app
COPY kb_core.py job_lock.py store.py ingest.py service.py /app/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ANONYMIZED_TELEMETRY=False

EXPOSE 8011
ENTRYPOINT ["python"]
CMD ["service.py"]
