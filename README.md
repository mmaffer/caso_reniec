# 🗳️ Caso 2 — Consulta Masiva ONPE 2026
**Maria Moya | Desarrollo de Soluciones en la Nube | S04**

Aplicación web que replica el portal de la ONPE y permite consultar si uno o varios ciudadanos son miembros de mesa para las Elecciones Generales 2026. Utiliza un motor de automatización para navegar el portal oficial y extraer la información en tiempo real.

---

## 📁 Estructura del Proyecto

```
caso2/
├── app.py                   # Flask + Selenium (Scraping Chrome Headless)
├── requirements.txt         # Flask, Selenium, requests
├── Dockerfile               # Imagen con Python + Chromium + WebDriver
├── .dockerignore
├── templates/
│   └── index.html           # UI para vincular con Google Sheets
└── README.md
```

---

## 🔍 ¿Cómo funciona el scraping?

A diferencia de un scraping tradicional por API, esta app utiliza **Selenium con Chrome en modo Headless** (invisible) para procesar los DNIs listados en el Sheet vinculado:
1. El bot abre una instancia de Chromium dentro del contenedor Docker.
2. Utiliza técnicas de **evasión de bots** (User-Agent móvil, simulación de movimientos, despacho de eventos Angular).
3. Ingresa el DNI, dispara los eventos de validación y presiona el botón de consulta.
4. Extrae los datos directamente del DOM (HTML) una vez que los componentes de la ONPE se han renderizado.

Para Google Sheets, se utiliza la exportación directa a CSV para una lectura veloz de los DNIs.

---

## 🚀 Pasos de Instalación y Ejecución

### Prerrequisito
```bash
docker --version   # Docker Desktop (Windows/Mac) o Engine (Linux)
```

### Ejecución con Docker

```bash
# 1. Construir la imagen
docker build -t onpe:v1.0 .

# 2. Ejecutar el contenedor
docker run -d -p 5000:5000 --name onpe-app onpe:v1.0

# 3. Ver logs en tiempo real
docker logs -f onpe-app

# 4. Abrir en el navegador
# http://localhost:5000
```

---

## 📊 Capacidades de la App

| Modo            | Descripción |
|-----------------|-------------|
| Google Sheets   | Sincronización masiva con hojas de cálculo públicas. |
| Exportación     | Descarga todos los resultados en formato CSV (sin XLSM/Macros). |

Los resultados incluyen: **Nombre Completo, Región, Provincia, Distrito, Local de Votación, Dirección y Referencia.**
