FROM python:3.11-slim-bookworm

WORKDIR /app

# Install pyserial
RUN pip install --no-cache-dir pyserial

# Copy the Python relay script
COPY witness_discovery.py .

# Use unbuffered Python to ensure logs appear immediately
ENTRYPOINT ["python", "-u", "witness_discovery.py"]
