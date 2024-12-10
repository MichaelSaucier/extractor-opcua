FROM python:3.11-slim
LABEL "com.transpara.vendor"="Transpara LLC"
LABEL "Component"="opcua"
LABEL "Module"="Interface"
LABEL "Base"="python:3.11-slim"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

WORKDIR /app

COPY ./requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade -r /app/requirements.txt

COPY ./prestart.sh /app/prestart.sh
COPY ./pre_startup.py /app/pre_startup.py
COPY ./app /app/app
COPY ./entrypoint.sh /app/
RUN chmod +x /app/entrypoint.sh

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD python /app/app/health.py

ENTRYPOINT ["sh","-c","/app/entrypoint.sh"]