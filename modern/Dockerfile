FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
RUN useradd --system --uid 10001 appuser && mkdir -p /app/data && chown appuser:appuser /app/data
USER appuser
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
