FROM python:3.11

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY kommo_to_bq_full_pipeline.py .

CMD ["python", "kommo_to_bq_full_pipeline.py"]