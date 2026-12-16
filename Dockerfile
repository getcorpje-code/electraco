FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 electra
COPY --chown=electra:electra access.py server.py seed.json ./
COPY --chown=electra:electra static/ ./static/
RUN mkdir -p /app/data && chown electra:electra /app/data
USER electra
ENV ELECTRA_DATA_DIR=/app/data PORT=3000
EXPOSE 3000
VOLUME ["/app/data"]
CMD ["python", "server.py"]
