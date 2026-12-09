FROM python:3.14-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY workflow workflow
COPY sql sql
COPY data/synthetic data/synthetic
COPY data/evaluation data/evaluation
COPY docs docs
COPY dashboard.py .
EXPOSE 8000
CMD ["python","-m","uvicorn","workflow.api:app","--host","0.0.0.0","--port","8000"]
