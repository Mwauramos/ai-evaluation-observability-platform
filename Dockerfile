FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 EVAL_DB=/vault/runs.sqlite3
WORKDIR /project
COPY requirements.txt requirements-dev.txt ./
RUN python -m pip install --no-cache-dir -r requirements-dev.txt \
    && useradd -m -u 10001 evaluator \
    && mkdir /vault && chown evaluator:evaluator /vault
COPY eval_platform eval_platform
COPY evaluation evaluation
COPY benchmarks benchmarks
COPY tests tests
COPY reports reports
USER evaluator
EXPOSE 8080
CMD ["python","-m","uvicorn","eval_platform.api:create_app","--factory","--host","0.0.0.0","--port","8080","--no-access-log"]
