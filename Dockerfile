FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir \
    -i https://pypi.tuna.tsinghua.edu.cn/simple \
    --trusted-host pypi.tuna.tsinghua.edu.cn \
    --default-timeout=120 \
    -r requirements.txt
COPY backend ./backend
COPY frontend ./frontend
COPY fixtures ./fixtures
ENV SEEDTRIAL_DB=/app/data/seedtrial.db
ENV SEEDTRIAL_STATIC=/app/frontend
RUN mkdir -p /app/data
EXPOSE 8000
CMD ["uvicorn", "app:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
