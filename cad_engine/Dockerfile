# Isolated, reproducible CadQuery / OpenCASCADE runtime (BL-005 / CI verify-cad-engine).
# Note: .gitlab-ci.yml runs `gcloud builds submit cad_engine --config=cad_engine/cloudbuild.yaml`,
# so Docker build context is `.` (= cad_engine/).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglu1-mesa \
    libxrender1 \
    libxi6 \
    libsm6 \
    libxext6 \
    libx11-6 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt

RUN useradd --create-home --shell /usr/sbin/nologin caduser

COPY pyproject.toml /app/pyproject.toml
COPY src/ /app/src/
COPY probes/ /app/probes/
COPY tests/ /app/tests/

RUN chown -R caduser:caduser /app
USER caduser

CMD ["python", "probes/verify_occt.py"]
