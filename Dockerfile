FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m appuser && mkdir /app/data && chown appuser:appuser /app/data
COPY app.py db.py intelligence.py resume_pdf.py final_features.py ./
COPY static ./static
USER appuser
ENV HOST=0.0.0.0 PORT=3000
EXPOSE 3000
CMD ["python","app.py"]
