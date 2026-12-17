FROM python:3.12-slim

# The slim image has no ping command
RUN apt-get update && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY host_monitor ./host_monitor

# hosts.txt and state.json live in /data so they survive restarts:
#   docker run -d --env-file .env -e HOSTS_FILE=/data/hosts.txt -e STATE_FILE=/data/state.json \
#              -v "$(pwd)/data:/data" host-monitor
CMD ["python", "-m", "host_monitor"]
