#!/bin/bash

# Start uvicorn server in background
#uvicorn app.api.main:app --host 0.0.0.0 --port 8000 &

# Start Python script in background
python -u /app/app/main.py 

# Wait for all background processes to complete
#wait
