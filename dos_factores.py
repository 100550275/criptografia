import time
import hmac
import secrets

VALIDEZ_SEGUNDOS = 300   # el codigo caduca a los 5 minutos
MAX_INTENTOS = 3         # 3 intentos antes de invalidar el codigo

# Codigos pendientes, SOLO en memoria (nunca se guardan en usuarios.json)
_pendientes = {}


def generar_codigo():
    # secrets usa el generador aleatorio seguro del sistema (no el random normal)
    return f"{secrets.randbelow(10**6):06d}"


def enviar_codigo(usuario):
    codigo = generar_codigo()
    _pendientes[usuario] = {
        "codigo": codigo,
        "caduca": time.time() + VALIDEZ_SEGUNDOS,
        "intentos": MAX_INTENTOS
    }
    print(f"[2FA] Codigo de verificacion enviado al dispositivo de {usuario}")
    print(f"[MOVIL SIMULADO] Certus: tu codigo de acceso es {codigo}")


def hay_codigo_pendiente(usuario):
    return usuario in _pendientes


def comprobar_codigo(usuario, introducido):
    pendiente = _pendientes.get(usuario)
    if pendiente is None:
        print("No hay ningun codigo pendiente, vuelve a iniciar sesion")
        return False

    if time.time() > pendiente["caduca"]:
        del _pendientes[usuario]
        print("El codigo ha caducado, vuelve a iniciar sesion")
        return False

    # Comparacion en tiempo constante, igual que con la contraseña
    if hmac.compare_digest(introducido.encode("utf-8"), pendiente["codigo"].encode("utf-8")):
        del _pendientes[usuario]          # un codigo solo sirve una vez
        print("[2FA] Codigo correcto")
        return True

    pendiente["intentos"] -= 1
    if pendiente["intentos"] == 0:
        del _pendientes[usuario]
        print("Demasiados intentos fallidos, vuelve a iniciar sesion")
        return False

    print(f"Codigo incorrecto. Te quedan {pendiente['intentos']} intentos")
    return False


def verificar_segundo_factor(usuario):
    enviar_codigo(usuario)
    while hay_codigo_pendiente(usuario):
        introducido = input("Codigo de verificacion: ").strip()
        if comprobar_codigo(usuario, introducido):
            return True
    return False