#!/bin/sh
# Called by the entrypoint, https://github.com/tiangolo/uvicorn-gunicorn-docker/blob/master/docker-images/python3.9.dockerfile
export APP_MODULE="${APP_MODULE:-app.main:app}"
export HOST="${HOST:-0.0.0.0}"
python3 -u pre_startup.py
