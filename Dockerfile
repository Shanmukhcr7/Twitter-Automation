FROM mcr.microsoft.com/playwright/python:v1.40.0-jammy

# Stream Python stdout/stderr immediately to Coolify/Docker logs
ENV PYTHONUNBUFFERED=1 \
    TZ=Asia/Kolkata

# Set working directory
WORKDIR /app

# Ensure logs, temp media, and persistent state directories exist
RUN mkdir -p /app/logs /app/media/temp /app/data

# Copy requirements first to leverage Docker cache
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Chromium + OS dependencies matching the installed playwright package
RUN playwright install --with-deps chromium

# Copy the rest of the project files
COPY . .

# Run the scheduler indefinitely in the background
CMD ["python", "-m", "scheduler.task_scheduler"]
