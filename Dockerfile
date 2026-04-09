# =============================================
# Dockerfile — Python + Chrome + Selenium
# =============================================
FROM python:3.11-slim

LABEL maintainer="maria.moya@tecsup.edu.pe"
LABEL description="Consulta Electoral ONPE 2026 - Selenium scraping"
LABEL version="3.0"

# Instalar Chrome y TODAS sus dependencias del sistema
RUN apt-get update && apt-get install -y \
    wget curl gnupg ca-certificates \
    chromium chromium-driver \
    libnss3 libatk1.0-0 libatk-bridge2.0-0 \
    libcups2 libdrm2 libxkbcommon0 libxcomposite1 \
    libxdamage1 libxfixes3 libxrandr2 libgbm1 \
    libasound2 libpango-1.0-0 libpangocairo-1.0-0 \
    libxshmfence1 libgl1 fonts-liberation \
    --no-install-recommends \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Decirle a Selenium dónde está Chrome
ENV CHROME_BIN=/usr/bin/chromium
ENV CHROMEDRIVER_PATH=/usr/bin/chromedriver
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY templates/ templates/

EXPOSE 5000
CMD ["python", "app.py"]