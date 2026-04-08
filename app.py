from flask import Flask, render_template, request, jsonify
import requests
import openpyxl
import socket
import os
import io
import time

app = Flask(__name__)

ONPE_BASE = "https://consultaelectoral.onpe.gob.pe"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "Referer": f"{ONPE_BASE}/",
    "Origin": ONPE_BASE,
}

def consultar_dni(dni: str) -> dict:
    """Consulta la API de la ONPE para un DNI."""
    try:
        resp = requests.post(
            f"{ONPE_BASE}/api/consulta",
            json={"dni": dni},
            headers=HEADERS,
            timeout=12,
        )
        if resp.status_code == 200:
            return {"dni": dni, "ok": True, "datos": resp.json()}
        return {"dni": dni, "ok": False, "error": f"HTTP {resp.status_code}"}
    except requests.exceptions.Timeout:
        return {"dni": dni, "ok": False, "error": "Tiempo de espera agotado"}
    except requests.exceptions.ConnectionError:
        return {"dni": dni, "ok": False, "error": "Sin conexion al servidor ONPE"}
    except Exception as e:
        return {"dni": dni, "ok": False, "error": str(e)}


def extraer_campos(resultado: dict) -> dict:
    """Normaliza los campos devueltos por la API de ONPE."""
    if not resultado.get("ok"):
        return resultado
    d = resultado.get("datos", {})
    es_miembro = bool(d.get("esMiembro") or d.get("es_miembro") or d.get("miembro"))
    return {
        "dni": resultado["dni"],
        "ok": True,
        "es_miembro": es_miembro,
        "nombre": d.get("nombre") or d.get("nombres") or "—",
        "rol": d.get("rol") or d.get("cargo") or ("Titular" if es_miembro else "—"),
        "region": d.get("region") or "—",
        "provincia": d.get("provincia") or "—",
        "distrito": d.get("distrito") or "—",
        "local": d.get("local") or d.get("localVotacion") or d.get("local_votacion") or "—",
        "direccion": d.get("direccion") or d.get("address") or "—",
        "mesa": d.get("mesa") or d.get("numMesa") or d.get("num_mesa") or "—",
    }


def leer_dnis_excel(file_bytes: bytes) -> list:
    """Extrae DNIs de la primera columna de un .xlsx."""
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes))
    ws = wb.active
    dnis = []
    for row in ws.iter_rows(min_row=1, values_only=True):
        cell = str(row[0]).strip() if row[0] is not None else ""
        if cell.isdigit() and len(cell) == 8:
            dnis.append(cell)
    return dnis


def leer_dnis_sheets(sheet_url: str) -> list:
    """Descarga un Google Sheet publico como CSV y extrae DNIs."""
    if "/edit" in sheet_url:
        base = sheet_url.split("/edit")[0]
    elif "/pub" in sheet_url:
        base = sheet_url.split("/pub")[0]
    else:
        base = sheet_url.rstrip("/")
    csv_url = f"{base}/export?format=csv&gid=0"
    resp = requests.get(csv_url, timeout=15)
    resp.raise_for_status()
    dnis = []
    for line in resp.text.splitlines():
        cell = line.split(",")[0].strip().strip('"')
        if cell.isdigit() and len(cell) == 8:
            dnis.append(cell)
    return dnis


@app.route("/")
def index():
    return render_template("index.html", hostname=socket.gethostname())


@app.route("/consultar-uno", methods=["POST"])
def consultar_uno():
    dni = request.form.get("dni", "").strip()
    if not dni or not dni.isdigit() or len(dni) != 8:
        return jsonify({"ok": False, "error": "DNI invalido: debe tener 8 digitos."})
    return jsonify(extraer_campos(consultar_dni(dni)))


@app.route("/consultar-lote", methods=["POST"])
def consultar_lote():
    errores = []
    dnis = []

    if "archivo" in request.files and request.files["archivo"].filename:
        try:
            dnis = leer_dnis_excel(request.files["archivo"].read())
        except Exception as e:
            return jsonify({"ok": False, "error": f"Error al leer Excel: {e}"})

    elif request.form.get("sheets_url", "").strip():
        try:
            dnis = leer_dnis_sheets(request.form["sheets_url"].strip())
        except Exception as e:
            return jsonify({"ok": False, "error": f"Error al leer Google Sheets: {e}"})

    elif request.form.get("dnis_texto", "").strip():
        for linea in request.form["dnis_texto"].strip().splitlines():
            dni = linea.strip().replace(" ", "")
            if dni.isdigit() and len(dni) == 8:
                dnis.append(dni)
            elif dni:
                errores.append(f"'{dni}' ignorado (no valido)")

    if not dnis:
        return jsonify({"ok": False, "error": "No se encontraron DNIs validos."})

    MAX = 50
    if len(dnis) > MAX:
        dnis = dnis[:MAX]
        errores.append(f"Solo se procesaron los primeros {MAX} DNIs.")

    resultados = []
    for dni in dnis:
        resultados.append(extraer_campos(consultar_dni(dni)))
        time.sleep(0.3)

    return jsonify({"ok": True, "total": len(resultados), "advertencias": errores, "resultados": resultados})


@app.route("/health")
def health():
    return jsonify({"status": "ok", "hostname": socket.gethostname()})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
