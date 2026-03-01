# Use Python 3.9 slim image
FROM python:3.9-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    cron \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY job_scraper.py .
COPY run_daily_scraper.py .
COPY keywords.txt .
COPY scraped_websites.txt .

# Create output directory
RUN mkdir -p /app/output

# Copy entrypoint script
COPY docker-entrypoint.sh .
RUN chmod +x docker-entrypoint.sh

# Set environment variables
ENV PYTHONUNBUFFERED=1

# Volume for output files (accessible from host)
VOLUME ["/app/output"]

# Run the entrypoint script
ENTRYPOINT ["/app/docker-entrypoint.sh"]
