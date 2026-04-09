from flask import Flask, render_template, request, jsonify
import requests
import socket
import os
import io
import time
import re
import sys

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.keys import Keys

app = Flask(__name__)

ONPE_URL = "https://consultaelectoral.onpe.gob.pe/inicio"


def crear_driver():
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--disable-infobars")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (Linux; Android 13; SM-G991B) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Mobile Safari/537.36"
    )
    opts.add_argument("--disable-gpu")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)

    chrome_bin = os.environ.get("CHROME_BIN", "/usr/bin/chromium")
    if os.path.exists(chrome_bin):
        opts.binary_location = chrome_bin
    
    driver = webdriver.Chrome(options=opts)
    
    # Sigilo extra contra detección de bots
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    driver.execute_script("""
        Object.defineProperty(navigator, 'languages', {get: () => ['es-PE', 'es', 'en-US', 'en']});
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
    """)
    
    driver.set_page_load_timeout(45)
    return driver


def esperar_angular(driver, timeout=30):
    """
    Espera a que Angular termine de renderizar usando
    document.readyState + polling del DOM hasta que
    aparezca contenido real en la página.
    """
    # 1. Esperar que la página cargue completamente
    WebDriverWait(driver, timeout).until(
        lambda d: d.execute_script("return document.readyState") == "complete"
    )

    # 2. Esperar que Angular esté estable (si usa NgZone)
    try:
        driver.execute_script("""
            return new Promise(resolve => {
                if (window.getAllAngularTestabilities) {
                    const testabilities = window.getAllAngularTestabilities();
                    let count = testabilities.length;
                    if (count === 0) { resolve(); return; }
                    testabilities.forEach(t => {
                        t.whenStable(() => { count--; if (count === 0) resolve(); });
                    });
                } else {
                    resolve();
                }
            });
        """)
    except Exception:
        pass

    time.sleep(1)


def esperar_resultado(driver, timeout=25):
    """
    Espera a que los resultados reales se rendericen o aparezca un mensaje de error.
    """
    wait = WebDriverWait(driver, timeout)
    try:
        # Esperar a que el DOM tenga los contenedores de datos con texto real
        wait.until(lambda d: d.execute_script("""
            var sel = '.contenedor_cardsc, .nombre_completo, .card-5, .cardb-5, .kafka, .m_mesa';
            var items = document.querySelectorAll(sel);
            for (var i=0; i < items.length; i++) {
                if (items[i].innerText.trim().length > 2) return true;
            }
            // Si aparece mensaje de error
            var txt = document.body.innerText;
            if (txt.includes('No se encontraron') || txt.includes('DNI no existe')) return true;
            return false;
        """))
        time.sleep(2)  # Margen para que Angular termine de procesar los bindings
        return True
    except:
        # DIAGNOSTICO: ¿Qué está viendo el bot antes de rendirse?
        try:
            current_text = driver.execute_script("return document.body.innerText.substring(0, 1000)").replace('\n', ' ')
            print(f"ERROR: No se detectaron resultados tras {timeout}s. El bot ve: [{current_text}]", flush=True)
        except: pass
        return False


def get_text(driver, selector, default="—"):
    try:
        el = driver.find_element(By.CSS_SELECTOR, selector)
        t = el.text.strip()
        return t if t else default
    except NoSuchElementException:
        return default


def consultar_dni_en_onpe(driver, dni):
    """Ingresa el DNI de forma simulada y hace clic en Consultar."""
    wait = WebDriverWait(driver, 15)
    
    # 1. Esperar a que la página cargue algo
    try:
        wait.until(lambda d: d.execute_script("return document.body.innerText.length") > 100)
    except: pass

    # 2. Intentar cerrar posibles modales o avisos iniciales
    try:
        botones_cerrar = driver.find_elements(By.CSS_SELECTOR, "button.close, .modal-footer button, #btnCerrar")
        for b in botones_cerrar:
            if b.is_displayed(): b.click()
    except: pass

    # 3. Búsqueda exhaustiva del input del DNI
    input_dni = None
    selectores_input = [
        "input[formcontrolname*='dni']",
        "input[placeholder*='DNI']",
        "input[maxlength='8']",
        "input#dni",
        "input[name='dni']",
        "input.form-control"
    ]
    
    intentos = 0
    while intentos < 2 and not input_dni:
        for selector in selectores_input:
            try:
                elementos = driver.find_elements(By.CSS_SELECTOR, selector)
                for el in elementos:
                    if el.is_displayed() and el.is_enabled():
                        input_dni = el
                        break
                if input_dni: break
            except: continue
        
        if not input_dni:
            driver.refresh()
            time.sleep(4)
            intentos += 1

    if not input_dni:
        # Debug: ¿Qué inputs hay en la página?
        all_inputs = driver.execute_script("""
            return Array.from(document.querySelectorAll('input')).map(i => ({
                id: i.id, name: i.name, placeholder: i.placeholder, class: i.className
            }));
        """)
        print(f"DEBUG: Inputs encontrados: {all_inputs}")
        raise Exception("No se encontró el campo para ingresar el DNI.")

    # 4. Escribir DNI con simulación de eventos para Angular
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", input_dni)
    time.sleep(0.5)
    print(f"CONSULTA DNI {dni}: Ingresando datos...", flush=True)
    
    input_dni.click()
    input_dni.send_keys(Keys.CONTROL + "a")
    input_dni.send_keys(Keys.DELETE)
    
    for char in dni:
        input_dni.send_keys(char)
        time.sleep(0.05)

    # DISPARAR EVENTOS: Crucial para evitar Error 500 en Angular
    driver.execute_script("""
        arguments[0].dispatchEvent(new Event('input', { bubbles: true }));
        arguments[0].dispatchEvent(new Event('change', { bubbles: true }));
        arguments[0].dispatchEvent(new Event('blur', { bubbles: true }));
    """, input_dni)
    
    time.sleep(1.2) # Pausa estratégica para que el servidor procese el modelo

    # 5. Clic en el botón Consultar
    print(f"CONSULTA DNI {dni}: Presionando botón Consultar...", flush=True)
    try:
        # Buscar botón por texto o tipo submit de forma exhaustiva
        btn = driver.execute_script("""
            return Array.from(document.querySelectorAll('button')).find(b => 
                (b.innerText.toLowerCase().includes('consultar') || b.type === 'submit')
                && b.offsetParent !== null
            );
        """)
        if btn:
            # Simular un click real de mouse para Angular
            driver.execute_script("""
                arguments[0].scrollIntoView({block: 'center'});
                arguments[0].click();
                arguments[0].dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, view: window}));
            """, btn)
        else:
            input_dni.send_keys(Keys.ENTER)
    except:
        input_dni.send_keys(Keys.ENTER)

    # 6. Esperar que el resultado renderice
    esperar_resultado(driver, timeout=25)


def scrape_dni(dni: str) -> dict:
    driver = None
    try:
        driver = crear_driver()
        driver.get(ONPE_URL)
        consultar_dni_en_onpe(driver, dni)

        # ── EXTRACCIÓN MAESTRA (Basada en capturas precisas) ─────────────────
        data = driver.execute_script("""
            function t(sel) {
                var el = document.querySelector(sel);
                return el ? el.innerText.trim() : null;
            }
            var d = {};
            
            // 1. Nombre (Captura 1: .nombre_apellido .apellido)
            d.nombre = t('.nombre_apellido .apellido') || t('.nombre_apellido') || t('.nombre_completo');
            
            // 2. Ubicación (Captura 2: .card-3 .local)
            d.ubicacion = t('.card-3 .local') || t('.local');
            
            // 3. Local (Captura 3: .direccion_local .dato)
            d.local = t('.direccion_local .dato') || t('.cardb-5 .local .dato') || t('.kafka .local');
            
            // 4. Dirección (Captura 3: div interno sin clase)
            var dirEl = document.querySelector('.direccion_local div:not(.dato):not(.txtReferencia)');
            d.direccion = dirEl ? dirEl.innerText.trim() : null;
            
            // 5. Referencia
            d.referencia = t('.txtReferencia');
            
            // 6. Mesa y Rol
            d.rol = t('.m_mesa');
            d.mesa = d.rol; // Fallback inicial
            
            // 7. Miembro de Mesa (Detección por texto, no solo por color)
            var c1 = document.querySelector('.card.card-1');
            var rolText = t('.m_mesa') || '';
            d.esMiembro = c1 && !rolText.toUpperCase().includes('NO ERES') && !rolText.toUpperCase().includes('NO ES');
            
            return d;
        """)

        # Procesar los resultados del script
        nombre = data.get("nombre") or "—"
        ubicacion_raw = data.get("ubicacion") or "—"
        local = data.get("local") or "—"
        direccion = data.get("direccion") or "—"
        referencia = data.get("referencia") or "—"
        es_miembro = data.get("esMiembro", False)
        rol = data.get("rol") or "—"
        mesa = "—"

        # Procesar Ubicación (Región / Prov / Dist)
        region = provincia = distrito = "—"
        if ubicacion_raw != "—" and "/" in ubicacion_raw:
            partes = [p.strip() for p in ubicacion_raw.split("/")]
            region    = partes[0] if len(partes) > 0 else "—"
            provincia = partes[1] if len(partes) > 1 else "—"
            distrito  = partes[2] if len(partes) > 2 else "—"

        # Limpiar Referencia de prefijos
        if referencia.lower().startswith("referencia:"):
            referencia = referencia[len("referencia:"):].strip()

        # Extraer número de Mesa si está en el rol o en el body
        if rol != "—":
            digit_match = re.search(r'(\d+)', rol)
            if digit_match: mesa = digit_match.group(1)
        
        if mesa == "—":
            try:
                txt = driver.execute_script("return document.body.innerText")
                m = re.search(r'[Mm]esa\s*[Nn]°?\s*:?\s*(\d+)', txt)
                if m: mesa = m.group(1)
            except: pass

        # Debug en consola de Docker
        print(f"SUCCESS DNI {dni}: Extraído con éxito.", flush=True)
        print(f"DEBUG DNI {dni}: Miembro={es_miembro}, Nombre={nombre}, Local={local}, Mesa={mesa}", flush=True)

        # SI LOGICA FALLA, MOSTRAR DIAGNÓSTICO
        if nombre == "—":
            source_snippet = driver.page_source[:2000].replace('\n', ' ')
            print(f"DIAGNOSTIC DNI {dni}: No se encontró nombre. DOM Snippet: {source_snippet}", flush=True)

        return {
            "dni": dni, "ok": True,
            "datos": {
                "esMiembro": es_miembro,
                "rol":       rol,
                "nombre":    nombre,
                "region":    region,
                "provincia": provincia,
                "distrito":  distrito,
                "local":     local,
                "direccion": direccion,
                "referencia": referencia,
                "mesa":      mesa,
            }
        }

        return {
            "dni": dni, "ok": True,
            "datos": {
                "esMiembro": es_miembro,
                "rol":       rol,
                "nombre":    nombre,
                "region":    region,
                "provincia": provincia,
                "distrito":  distrito,
                "local":     local,
                "direccion": direccion,
                "referencia": referencia,
                "mesa":      mesa,
            }
        }

    except TimeoutException:
        return {"dni": dni, "ok": False,
                "error": "Tiempo de espera agotado al cargar el portal de la ONPE."}
    except Exception as e:
        return {"dni": dni, "ok": False, "error": str(e)}
    finally:
        if driver:
            try: driver.quit()
            except Exception: pass


# ── Debug endpoint ────────────────────────────────────────────────────────────

@app.route("/debug-dni", methods=["POST"])
def debug_dni():
    dni = request.form.get("dni", "").strip()
    if not dni or not dni.isdigit() or len(dni) != 8:
        return jsonify({"ok": False, "error": "DNI invalido"})

    driver = None
    try:
        driver = crear_driver()
        driver.get(ONPE_URL)
        consultar_dni_en_onpe(driver, dni)

        # Capturar texto visible completo
        body_text = driver.execute_script("return document.body.innerText")

        # Probar todos los selectores clave
        selectores = [
            ".card.card-1", ".card.card-2", ".card.card-3",
            ".card.card-1.red", ".m_mesa",
            ".nombre_completo", ".nombre_apellido", ".bloque_datos",
            ".contenedor_cardsc", ".contenedor_local",
            ".kafka", ".local", ".direccion_local",
            ".direccion_local .dato", ".txtReferencia",
            "app-caso-1", "app-local-de-votacion",
            ".card-5", ".cardb-5",
        ]
        resultados = {}
        for sel in selectores:
            try:
                els = driver.find_elements(By.CSS_SELECTOR, sel)
                resultados[sel] = [e.text.strip() for e in els if e.text.strip()]
            except Exception as ex:
                resultados[sel] = f"ERROR: {ex}"

        # HTML del componente principal
        html = driver.execute_script("""
            var el = document.querySelector('app-local-de-votacion')
                  || document.querySelector('.local_votacion')
                  || document.querySelector('.contenedor_cardsc')
                  || document.querySelector('app-root');
            return el ? el.innerHTML.substring(0, 4000) : document.body.innerHTML.substring(0, 4000);
        """)

        return jsonify({
            "ok": True,
            "body_text_primeros_500": body_text[:500],
            "body_text_largo": len(body_text),
            "selectores": resultados,
            "html_componente": html,
        })

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})
    finally:
        if driver:
            try: driver.quit()
            except Exception: pass


def extraer_campos(r: dict) -> dict:
    if not r.get("ok"):
        return r
    d = r["datos"]
    return {
        "dni":        r["dni"],
        "ok":         True,
        "es_miembro": d.get("esMiembro", False),
        "nombre":     d.get("nombre", "—") or "—",
        "rol":        d.get("rol", "—") or "—",
        "region":     d.get("region", "—") or "—",
        "provincia":  d.get("provincia", "—") or "—",
        "distrito":   d.get("distrito", "—") or "—",
        "local":      d.get("local", "—") or "—",
        "direccion":  d.get("direccion", "—") or "—",
        "referencia": d.get("referencia", "—") or "—",
        "mesa":       d.get("mesa", "—") or "—",
    }


def leer_dnis_sheets(url: str) -> list:
    if "/edit" in url:
        base = url.split("/edit")[0]
    elif "/pub" in url:
        base = url.split("/pub")[0]
    else:
        base = url.rstrip("/")
    resp = requests.get(f"{base}/export?format=csv&gid=0", timeout=15)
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


@app.route("/consultar-lote", methods=["POST"])
def consultar_lote():
    errores = []
    dnis = []

    if request.form.get("sheets_url", "").strip():
        try:
            dnis = leer_dnis_sheets(request.form["sheets_url"].strip())
        except Exception as e:
            return jsonify({"ok": False, "error": f"Error al leer Google Sheets: {e}"})
    else:
        return jsonify({"ok": False,
                        "error": "Ingresa una URL de Google Sheets."})

    if not dnis:
        return jsonify({"ok": False,
                        "error": "No se encontraron DNIs validos (8 digitos) en el archivo."})

    MAX = 20
    if len(dnis) > MAX:
        dnis = dnis[:MAX]
        errores.append(f"Solo se procesaron los primeros {MAX} DNIs.")

    resultados = [extraer_campos(scrape_dni(d)) for d in dnis]

    return jsonify({
        "ok": True, "total": len(resultados),
        "advertencias": errores, "resultados": resultados,
    })


@app.route("/health")
def health():
    return jsonify({"status": "ok", "hostname": socket.gethostname()})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)