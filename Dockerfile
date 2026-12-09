# bookworm fixado: a versão mais nova do Debian (trixie) não tem o JDK 17
FROM python:3.10-slim-bookworm

# JDK 17 para o Spark; procps porque os scripts do Spark usam "ps"
RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-17-jre-headless procps \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x run.sh
ENV PYSPARK_PYTHON=python3

# Sem rede o Java não resolve o nome do container; o Spark passa a usar o loopback
ENV SPARK_LOCAL_IP=127.0.0.1 \
    SPARK_LOCAL_HOSTNAME=localhost
