FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home twiggy && mkdir -p /data && chown twiggy:twiggy /data
COPY twiggy ./twiggy
COPY contracts ./contracts
COPY data ./data
COPY run.py .
ENV TWIGGY_DB=/data/twiggy.sqlite3 PORT=8000 PYTHONUNBUFFERED=1
USER twiggy
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/ready',timeout=3)"
CMD ["python","run.py"]
