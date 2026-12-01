import hashlib
import hmac
import os
from dal.conexion_DB import SessionLocal
from dal.modelos.usuarios import Usuario

_ALGORITMO = "pbkdf2_sha256"
_ITERACIONES = 260_000


def hashear_password(password: str) -> str:
    """Genera un hash PBKDF2-HMAC-SHA256 con salt aleatorio."""
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _ITERACIONES,
    ).hex()
    return f"{_ALGORITMO}${_ITERACIONES}${salt}${dk}"


def _es_hash_valido(valor: str) -> bool:
    partes = (valor or "").split("$")
    return len(partes) == 4 and partes[0] == _ALGORITMO and partes[1].isdigit()


def _verificar_password_hasheada(password_plana: str, almacenada: str) -> bool:
    try:
        _, iter_str, salt, hash_esperado = almacenada.split("$")
        iteraciones = int(iter_str)
        dk_calculado = hashlib.pbkdf2_hmac(
            "sha256",
            password_plana.encode("utf-8"),
            salt.encode("utf-8"),
            iteraciones,
        ).hex()
        return hmac.compare_digest(dk_calculado, hash_esperado)
    except Exception:
        return False


def verificar_credenciales(username, password):
    """Verifica usuario y contraseña; migra automáticamente contraseñas antiguas a hash."""
    sesion = SessionLocal()
    try:
        user = sesion.query(Usuario).filter(Usuario.username == username).first()
        if not user or user.activo is False:
            return None

        almacenada = user.password or ""
        if _es_hash_valido(almacenada):
            valido = _verificar_password_hasheada(password, almacenada)
        else:
            valido = hmac.compare_digest(almacenada, password)
            if valido:
                user.password = hashear_password(password)
                sesion.commit()

        if valido:
            return {
                "id": user.id,
                "nombre": user.nombre,
                "username": user.username,
                "rol": user.rol
            }
        return None
    except Exception:
        sesion.rollback()
        raise
    finally:
        sesion.close()


def hay_usuarios_registrados():
    """Retorna True si existe al menos un usuario en la base de datos."""
    sesion = SessionLocal()
    try:
        return sesion.query(Usuario).first() is not None
    finally:
        sesion.close()


def crear_usuario(nombre, username, password, rol="Administrador"):
    """Registra un nuevo usuario en la base de datos con contraseña hasheada."""
    sesion = SessionLocal()
    try:
        existente = sesion.query(Usuario).filter(Usuario.username == username).first()
        if existente:
            return False, "Ese nombre de usuario ya está en uso."

        nuevo = Usuario(
            nombre=nombre,
            username=username,
            password=hashear_password(password),
            rol=rol
        )
        if getattr(nuevo, "activo", None) is None:
            nuevo.activo = True

        sesion.add(nuevo)
        sesion.commit()
        sesion.refresh(nuevo)

        return True, {
            "id": nuevo.id,
            "nombre": nuevo.nombre,
            "username": nuevo.username,
            "rol": nuevo.rol
        }
    except Exception as e:
        sesion.rollback()
        return False, f"Error al crear usuario: {str(e)}"
    finally:
        sesion.close()


def obtener_usuarios():
    sesion = SessionLocal()
    try:
        usuarios = sesion.query(Usuario).all()
        return [
            {
                "id": u.id,
                "nombre": u.nombre,
                "username": u.username,
                "rol": u.rol,
                "activo": u.activo
            }
            for u in usuarios
        ]
    finally:
        sesion.close()


def cambiar_estado_usuario(usuario_id, estado_nuevo):
    sesion = SessionLocal()
    try:
        user = sesion.query(Usuario).filter(Usuario.id == usuario_id).first()
        if not user:
            return False, "Usuario no encontrado."

        if not estado_nuevo:
            if user.id == 1 or user.username == "admin":
                return False, "Por seguridad, no se puede deshabilitar al administrador principal."

            if user.rol == "Administrador":
                admins_activos = sesion.query(Usuario).filter(
                    Usuario.rol == "Administrador",
                    Usuario.activo == True
                ).count()
                if admins_activos <= 1:
                    return False, "Debe quedar al menos un Administrador activo en el sistema."

        user.activo = estado_nuevo
        sesion.commit()
        return True, "Estado de usuario actualizado."
    finally:
        sesion.close()