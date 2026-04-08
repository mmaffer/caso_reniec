# =============================================
# Dockerfile  (imagen base)  ~130 MB
# =============================================
FROM python:3.11-slim

LABEL maintainer="maria.moya@tecsup.edu.pe"
LABEL description="Consulta Electoral ONPE 2026 - Verificador masivo de Miembro de Mesa"
LABEL version="1.0"

WORKDIR /app

# Copiar dependencias primero (mejor caché)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código y plantillas
COPY app.py .
COPY templates/ templates/

EXPOSE 5000

CMD ["python", "app.py"]
