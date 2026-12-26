FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY task_api ./task_api
RUN useradd --create-home app && mkdir /data && chown app /data
USER app
ENV DATABASE=/data/tasks.db
EXPOSE 8000
CMD ["uvicorn", "--factory", "task_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
