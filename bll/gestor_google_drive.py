import json
import os
import sqlite3
import tempfile
import threading
from datetime import datetime

from dal.conexion_DB import CARPETA_CONFIG, RUTA_DB

from bll.config_features import HABILITAR_GOOGLE_DRIVE

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    GOOGLE_LIBS_DISPONIBLES = True
except ImportError:
    GOOGLE_LIBS_DISPONIBLES = False


SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
]

RUTA_CREDENTIALS = os.path.join(CARPETA_CONFIG, "credentials.json")
RUTA_TOKEN = os.path.join(CARPETA_CONFIG, "token_drive.json")
RUTA_CONFIG = os.path.join(CARPETA_CONFIG, "config.json")
NOMBRE_CARPETA_DRIVE = "Respaldos_Datos_Tienda"

_CLIENT_ID_PARTES = ("33627069870-", "gso0mmh1inp5i6qgt5qcbua24369hs63.apps.googleusercontent.com")
_CLIENT_SECRET_PARTES = ("GOCSPX-", "UOFin6RMDOr_TW9mlyqyhk-aQtc9")
_PROJECT_ID = "project-c70eea80-9240-410a-9c7"

_lock_backup = threading.Lock()
_backup_en_curso = False


def _asegurar_credentials_json():
    """Genera credentials.json en CARPETA_CONFIG si aún no existe en la PC."""
    if os.path.exists(RUTA_CREDENTIALS):
        return True

    payload = {
        "installed": {
            "client_id": "".join(_CLIENT_ID_PARTES),
            "project_id": _PROJECT_ID,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "client_secret": "".join(_CLIENT_SECRET_PARTES),
            "redirect_uris": ["http://localhost"],
        }
    }

    os.makedirs(CARPETA_CONFIG, exist_ok=True)
    with open(RUTA_CREDENTIALS, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return True


def esta_backup_en_progreso():
    """Indica si hay un hilo subiendo un respaldo en este momento."""
    with _lock_backup:
        return _backup_en_curso


def _set_backup_en_progreso(valor):
    global _backup_en_curso
    with _lock_backup:
        _backup_en_curso = bool(valor)


def _leer_config_drive():
    if not os.path.exists(RUTA_CONFIG):
        return {}
    try:
        with open(RUTA_CONFIG, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _guardar_config_drive(campos):
    os.makedirs(CARPETA_CONFIG, exist_ok=True)
    data = _leer_config_drive()
    data.update(campos)
    with open(RUTA_CONFIG, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def obtener_estado_drive():
    """Retorna diccionario con el estado actual de vinculación."""
    
    if not HABILITAR_GOOGLE_DRIVE:
        return {
            "librerias_ok": False,
            "credentials_ok": False,
            "vinculado": False,
            "correo": "",
            "ultimo_backup": "Nunca",
            "backup_auto": False,
        }

    else:

        _asegurar_credentials_json()
        cfg = _leer_config_drive()
        vinculado = os.path.exists(RUTA_TOKEN) and bool(cfg.get("drive_vinculado", False))

        return {
            "librerias_ok": GOOGLE_LIBS_DISPONIBLES,
            "credentials_ok": os.path.exists(RUTA_CREDENTIALS),
            "vinculado": vinculado,
            "correo": cfg.get("drive_correo", ""),
            "ultimo_backup": cfg.get("drive_ultimo_backup", "Nunca"),
            "backup_auto": bool(cfg.get("drive_backup_auto", True)),
        }


def establecer_backup_automatico(activo):
    """Guarda la preferencia de respaldo automático al cerrar caja."""
    _guardar_config_drive({"drive_backup_auto": bool(activo)})


def _obtener_credenciales(interactivo=False):
    if not GOOGLE_LIBS_DISPONIBLES:
        raise RuntimeError("Faltan las librerías de Google Drive (pip install -r requirements.txt).")

    creds = None
    if os.path.exists(RUTA_TOKEN):
        creds = Credentials.from_authorized_user_file(RUTA_TOKEN, SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(RUTA_TOKEN, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
        return creds

    if not interactivo:
        return None

    _asegurar_credentials_json()
    if not os.path.exists(RUTA_CREDENTIALS):
        raise FileNotFoundError(
            f"No se encontró credentials.json en:\n{RUTA_CREDENTIALS}"
        )

    flow = InstalledAppFlow.from_client_secrets_file(RUTA_CREDENTIALS, SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    os.makedirs(CARPETA_CONFIG, exist_ok=True)
    with open(RUTA_TOKEN, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
    return creds


def vincular_cuenta_drive():
    """Abre el navegador para autenticar Google Drive y guarda el correo asociado."""
    
    if not HABILITAR_GOOGLE_DRIVE:
        return False, "La funcionalidad de Google Drive está deshabilitada en la configuración."

    else:

        try:
            creds = _obtener_credenciales(interactivo=True)
            servicio_oauth = build("oauth2", "v2", credentials=creds)
            info_usuario = servicio_oauth.userinfo().get().execute()
            correo = info_usuario.get("email", "Cuenta vinculada")

            _guardar_config_drive({
                "drive_vinculado": True,
                "drive_correo": correo,
            })
            return True, f"Cuenta vinculada: {correo}"
        except Exception as e:
            return False, f"No se pudo vincular Google Drive: {str(e)}"


def desvincular_cuenta_drive():
    """Elimina el token local y marca la cuenta como desvinculada."""
    try:
        if os.path.exists(RUTA_TOKEN):
            os.remove(RUTA_TOKEN)
        _guardar_config_drive({
            "drive_vinculado": False,
            "drive_correo": "",
        })
        return True, "Cuenta de Google Drive desvinculada."
    except Exception as e:
        return False, f"Error al desvincular: {str(e)}"


def _obtener_o_crear_carpeta_drive(servicio_drive):
    query = (
        f"name = '{NOMBRE_CARPETA_DRIVE}' and "
        "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    res = servicio_drive.files().list(q=query, spaces="drive", fields="files(id, name)").execute()
    archivos = res.get("files", [])
    if archivos:
        return archivos[0]["id"]

    metadata = {
        "name": NOMBRE_CARPETA_DRIVE,
        "mimeType": "application/vnd.google-apps.folder",
    }
    carpeta = servicio_drive.files().create(body=metadata, fields="id").execute()
    return carpeta.get("id")


def _crear_copia_segura_sqlite():
    """Usa la API nativa de backup de SQLite para copiar la BD sin bloquear transacciones."""
    if not os.path.exists(RUTA_DB):
        raise FileNotFoundError("No se encontró la base de datos local.")

    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta_temp = os.path.join(tempfile.gettempdir(), f"backup_pos_{marca}.db")

    src = sqlite3.connect(RUTA_DB)
    dst = sqlite3.connect(ruta_temp)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    return ruta_temp


def ejecutar_respaldo_drive():
    """Realiza el respaldo síncrono (llamado desde un hilo trabajador)."""
    if esta_backup_en_progreso():
        return False, "Ya hay un respaldo subiéndose en este momento."

    estado = obtener_estado_drive()
    if not estado["vinculado"]:
        return False, "Google Drive no está vinculado."

    _set_backup_en_progreso(True)
    ruta_temp = None
    try:
        creds = _obtener_credenciales(interactivo=False)
        if not creds:
            return False, "La sesión de Google Drive expiró. Vuelve a vincular la cuenta."

        ruta_temp = _crear_copia_segura_sqlite()
        servicio_drive = build("drive", "v3", credentials=creds)
        carpeta_id = _obtener_o_crear_carpeta_drive(servicio_drive)

        nombre_remoto = os.path.basename(ruta_temp)
        metadata = {
            "name": nombre_remoto,
            "parents": [carpeta_id],
        }
        media = MediaFileUpload(ruta_temp, mimetype="application/x-sqlite3", resumable=False)
        servicio_drive.files().create(body=metadata, media_body=media, fields="id").execute()

        fecha_str = datetime.now().strftime("%d-%m-%Y %I:%M:%S %p")
        _guardar_config_drive({"drive_ultimo_backup": fecha_str})
        return True, f"Respaldo completado en Drive ({fecha_str})."

    except Exception as e:
        return False, f"Error al subir respaldo a Drive: {str(e)}"

    finally:
        _set_backup_en_progreso(False)
        if ruta_temp and os.path.exists(ruta_temp):
            try:
                os.remove(ruta_temp)
            except Exception:
                pass


def iniciar_respaldo_en_segundo_plano(on_inicio=None, on_fin=None):
    """Lanza el respaldo en un hilo demonio sin bloquear la UI."""
    estado = obtener_estado_drive()
    if not estado["vinculado"] or esta_backup_en_progreso():
        return None

    if callable(on_inicio):
        on_inicio()

    def _worker():
        exito, mensaje = ejecutar_respaldo_drive()
        if callable(on_fin):
            on_fin(exito, mensaje)

    hilo = threading.Thread(target=_worker, name="HiloBackupGoogleDrive", daemon=True)
    hilo.start()
    return hilo