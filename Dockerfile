FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/elf
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY meeting_lab meeting_lab
ADD --checksum=sha256:c11b0602fadbfbf3398253108d4116d832d2993d756d2a597a20c82054647201 https://cdn.jsdelivr.net/npm/livekit-client@2.26.3/dist/livekit-client.umd.min.js /srv/elf/meeting_lab/sdk.js
RUN chmod 644 meeting_lab/sdk.js
COPY app app
COPY migrations migrations
COPY alembic.ini .
RUN useradd --system --uid 10001 elf && mkdir -p storage/parcels && chown -R elf storage
USER elf
EXPOSE 8000
CMD ["sh", "-ec", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
