FROM tiangolo/uvicorn-gunicorn-fastapi:python3.11-slim
LABEL "com.transpara.vendor"="Transpara LLC"
LABEL "Component"="opcua"
LABEL "Module"="Interface"
LABEL "Base"="tiangolo/uvicorn-gunicorn-fastapi:python3.11"

ENV WORKERS=1


COPY ./requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade -r /app/requirements.txt
COPY ./prestart.sh /app/prestart.sh
COPY ./pre_startup.py /app/pre_startup.py
COPY ./app /app/app
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD python /app/app/health.py