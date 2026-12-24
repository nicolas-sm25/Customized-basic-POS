import json
import re
import ssl
import threading
import urllib.error
import urllib.request

import time

from bll.config_features import HABILITAR_API_PRODUCTOS


URL_OFF_V2 = "https://world.openfoodfacts.org/api/v2/product/{codigo}.json"
URL_OFF_V0 = "https://world.openfoodfacts.org/api/v0/product/{codigo}.json"
URL_UPCITEMDB = "https://api.upcitemdb.com/prod/trial/lookup?upc={codigo}"
USER_AGENT = "Customized-Basic-POS/2.0.1 (sorianomedinanicolas@gmail.com)"


def _limpiar_texto_producto(nombre, marca="", presentacion=""):
    """Normaliza nombres de APIs públicas (mayúsculas, marcas repetidas, espacios)."""
    nombre = re.sub(r"\s+", " ", (nombre or "")).strip()
    marca = re.sub(r"\s+", " ", (marca or "")).strip()
    presentacion = re.sub(r"\s+", " ", (presentacion or "")).strip()

    if nombre.lower() in ("", "unknown", "sin nombre", "n/a", "none", "null", "producto"):
        nombre = ""

    if nombre and (nombre.isupper() or nombre.islower()):
        nombre = nombre.title()

    if marca and (marca.isupper() or marca.islower()):
        marca = marca.title()

    if marca and nombre and marca.lower() not in nombre.lower() and len(marca) <= 25:
        nombre = f"{marca} {nombre}"
    elif marca and not nombre:
        nombre = marca

    if nombre and presentacion and presentacion.lower() not in nombre.lower():
        nombre = f"{nombre} {presentacion}"

    return nombre[:100].strip()


def _hacer_get_json(url, timeout=8):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            cuerpo = resp.read().decode("utf-8", errors="replace")
            return json.loads(cuerpo)
    except urllib.error.URLError as e:

        if "CERTIFICATE_VERIFY_FAILED" in str(e):
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                cuerpo = resp.read().decode("utf-8", errors="replace")
                return json.loads(cuerpo)
        raise


def _extraer_datos_off(prod, codigo):
    nombre_crudo = (
        prod.get("product_name_es")
        or prod.get("product_name")
        or prod.get("product_name_en")
        or prod.get("abbreviated_product_name_es")
        or prod.get("abbreviated_product_name")
        or prod.get("generic_name_es")
        or prod.get("generic_name")
        or ""
    )

    if not nombre_crudo.strip() and prod.get("categories"):
        cats = [c.split(":")[-1].strip() for c in str(prod.get("categories")).split(",") if c.strip()]
        if cats:
            nombre_crudo = cats[-1]

    marca = (prod.get("brands") or "").split(",")[0]
    presentacion = prod.get("quantity") or ""

    nombre_limpio = _limpiar_texto_producto(nombre_crudo, marca, presentacion)
    if not nombre_limpio:
        nombre_limpio = f"Producto {codigo}"

    return {
        "codigo_barras": codigo,
        "nombre": nombre_limpio,
        "marca": marca.strip(),
        "presentacion": presentacion.strip(),
        "fuente": "Open Food Facts"
    }


def _consultar_open_food_facts(codigo, timeout=8):
    errores_red = []
    for plantilla_url in (URL_OFF_V2, URL_OFF_V0):
        try:
            data = _hacer_get_json(plantilla_url.format(codigo=codigo), timeout=timeout)
            if data.get("status") == 1 and isinstance(data.get("product"), dict):
                return _extraer_datos_off(data["product"], codigo), None

            if data.get("status") == 0:
                return None, None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, None
            errores_red.append(f"HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError) as e:
            errores_red.append(str(e))
        except Exception as e:
            errores_red.append(str(e))

    return None, (errores_red[0] if errores_red else None)


def _consultar_upcitemdb(codigo, timeout=6):
    try:
        data = _hacer_get_json(URL_UPCITEMDB.format(codigo=codigo), timeout=timeout)
        items = data.get("items") or []
        if items and isinstance(items[0], dict):
            item = items[0]
            nombre_crudo = item.get("title") or item.get("description") or ""
            marca = item.get("brand") or ""
            presentacion = item.get("size") or ""

            nombre_limpio = _limpiar_texto_producto(nombre_crudo, marca, presentacion)
            if nombre_limpio:
                return {
                    "codigo_barras": codigo,
                    "nombre": nombre_limpio,
                    "marca": marca.strip(),
                    "presentacion": presentacion.strip(),
                    "fuente": "UPCitemdb"
                }, None
    except urllib.error.HTTPError as e:
        if e.code in (400, 404, 429):
            return None, None
        return None, f"HTTP {e.code}"
    except (urllib.error.URLError, TimeoutError) as e:
        return None, str(e)
    except Exception as e:
        return None, str(e)
    return None, None


def consultar_producto_api(codigo_barras, timeout=8):
    """
    Consulta en cascada Open Food Facts (v2/v0) y UPCitemdb.
    Retorna: (estado, datos_dict, mensaje)
    """
    
    codigo_limpio = (codigo_barras or "").strip()
    if not codigo_limpio.isdigit():
        return "ERROR", None, "El código de barras debe contener únicamente números."
    
    codigo_limpio = re.sub(r"\s+", "", (codigo_barras or ""))
    if not codigo_limpio:
        return "ERROR", None, "Código de barras vacío."

    resultado, err_off = _consultar_open_food_facts(codigo_limpio, timeout=timeout)
    if resultado:
        return "OK", resultado, f"Encontrado vía {resultado['fuente']}."

    resultado_upc, err_upc = _consultar_upcitemdb(codigo_limpio, timeout=min(timeout, 6))
    if resultado_upc:
        return "OK", resultado_upc, f"Encontrado vía {resultado_upc['fuente']}."

    if err_off or err_upc:
        print(f"[API Debug] OFF: {err_off} | UPC: {err_upc}")
        return "SIN_CONEXION", None, "No hay conexión a internet o el tiempo de espera se agotó."

    return "NO_ENCONTRADO", None, "El código no está registrado en las bases públicas."


def consultar_producto_en_segundo_plano(codigo_barras, on_complete, timeout=30):
    """Ejecuta la consulta en un hilo demonio sin bloquear la UI."""
    
    if not HABILITAR_API_PRODUCTOS:
        if callable(on_complete):
            on_complete("DESHABILITADO", None, "La consulta de productos está deshabilitada.")
        return None
    
    else:

        def _worker():
            estado, datos, mensaje = consultar_producto_api(codigo_barras, timeout=timeout)
            if callable(on_complete):
                on_complete(estado, datos, mensaje)

        hilo = threading.Thread(
            target=_worker,
            name=f"HiloConsultaAPI_{codigo_barras}",
            daemon=True
        )
        hilo.start()
        return hilo