FROM python:3.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src \
    PYSPARK_PYTHON=python3 \
    PYSPARK_DRIVER_PYTHON=python3 \
    JAVA_HOME=/usr/lib/jvm/default-java

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        openjdk-17-jre-headless \
        procps \
    && ln -sfn "$(dirname "$(dirname "$(readlink -f "$(which java)")")")" /usr/lib/jvm/default-java \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

ENV SPARK_LOCAL_IP=127.0.0.1

COPY run.sh gerar_dados.py ./
COPY src/ ./src/
COPY tests/ ./tests/
COPY data/amostra/ ./data/amostra/
COPY aws-lab/job/ ./aws-lab/job/

RUN sed -i 's/\r$//' /app/run.sh \
    && chmod +x /app/run.sh

CMD ["bash"]
