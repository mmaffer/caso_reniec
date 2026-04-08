# 🗳️ Caso 2 — Consulta Masiva ONPE 2026
**Jaime Farfán | Desarrollo de Soluciones en la Nube | S04**

Aplicación web que replica el portal de la ONPE y permite consultar si uno o varios ciudadanos son miembros de mesa para las Elecciones Generales 2026. Soporta consulta individual, carga desde **Excel (.xlsx)**, **Google Sheets** y lista manual de DNIs.

---

## 📁 Estructura del Proyecto

```
caso2/
├── app.py                   # Flask + scraping ONPE + lectura Excel/Sheets
├── requirements.txt         # Flask, requests, openpyxl
├── Dockerfile               # Imagen base python:3.11-slim  (~130 MB)
├── Dockerfile.optimizado    # Alpine + usuario no-root       (~55 MB)
├── Dockerfile.multistage    # Multi-stage build              (~26 MB)
├── .dockerignore
├── templates/
│   └── index.html           # UI con 4 modos de consulta
└── README.md
```

---

## 🔍 ¿Cómo funciona el scraping?

`app.py` hace peticiones HTTP POST a `https://consultaelectoral.onpe.gob.pe/api/consulta`
imitando las cabeceras de un navegador real (`User-Agent`, `Referer`, `Origin`).
La respuesta JSON se normaliza y se muestra en la interfaz.

Para Google Sheets, convierte la URL de edición a URL de exportación CSV
(`/export?format=csv&gid=0`) y parsea la primera columna.
Para Excel, usa `openpyxl` para leer la primera columna del archivo `.xlsx`.

---

## 🚀 Pasos de Instalación y Ejecución

### Prerrequisito
```bash
docker --version   # Docker 20+ recomendado
```

---

### Opción A — Dockerfile base

```bash
# 1. Construir
docker build -t onpe:v1.0 .

# 2. Ejecutar
docker run -d -p 5000:5000 --name onpe-app onpe:v1.0

# 3. Verificar
docker ps
docker logs onpe-app

# 4. Abrir en el navegador
#    http://localhost:5000
```

---

### Opción B — Dockerfile optimizado (Alpine)

```bash
docker build -f Dockerfile.optimizado -t onpe:v1.1-alpine .
docker run -d -p 5001:5000 --name onpe-opt onpe:v1.1-alpine
# http://localhost:5001
```

---

### Opción C — Dockerfile multi-stage (más ligero)

```bash
docker build -f Dockerfile.multistage -t onpe:v1.2-multistage .
docker run -d -p 5002:5000 --name onpe-ms onpe:v1.2-multistage
# http://localhost:5002
```

---

### Comparar tamaños

```bash
docker images | grep onpe
```

| Imagen              | Base               | Tamaño aprox. |
|---------------------|--------------------|---------------|
| onpe:v1.0           | python:3.11-slim   | ~130 MB       |
| onpe:v1.1-alpine    | python:3.11-alpine | ~55 MB        |
| onpe:v1.2-multistage| python:3.11-alpine | ~26 MB        |

---

### Limpiar todo

```bash
docker stop onpe-app onpe-opt onpe-ms
docker rm   onpe-app onpe-opt onpe-ms
docker rmi  onpe:v1.0 onpe:v1.1-alpine onpe:v1.2-multistage
```

---

## 📊 Cómo usar la app

| Modo            | Descripción |
|-----------------|-------------|
| DNI individual  | Ingresa un DNI y consulta al instante |
| Subir Excel     | Arrastra un `.xlsx` con DNIs en la primera columna |
| Google Sheets   | Pega la URL de un Sheet público; se descarga automáticamente |
| Lista manual    | Pega DNIs uno por línea (máx. 50) |

Los resultados muestran: **DNI, nombre, rol (titular/suplente), región, provincia, distrito, local de votación y dirección**. Se puede exportar a CSV.

---

## 🔗 URL del Repositorio

```
https://github.com/TU_USUARIO/caso2-onpe-consulta
```

> Reemplaza `TU_USUARIO` con tu usuario de GitHub y sube el proyecto con:
> ```bash
> git init && git add . && git commit -m "Caso 2: Consulta Electoral ONPE"
> git remote add origin https://github.com/TU_USUARIO/caso2-onpe-consulta.git
> git push -u origin main
> ```

---

## 📌 Conclusiones

- **Docker** empaqueta la app y sus dependencias, garantizando portabilidad total.
- **Alpine** reduce el tamaño de imagen en ~58% respecto a Debian-slim.
- **Multi-stage build** separa compilación de ejecución, logrando la imagen más liviana (~80% menor).
- **openpyxl** permite leer archivos Excel sin depender de Microsoft Office.
- **El scraping HTTP** con cabeceras de navegador real es la técnica estándar para consumir portales que no exponen API pública.
- **Un usuario no-root** en Docker es buena práctica de seguridad en producción.
