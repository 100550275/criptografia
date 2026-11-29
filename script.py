from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
import getpass
import string
import json
from Crypto.Hash import SHA256
import os
import hmac
from dos_factores import verificar_segundo_factor
from cripto import generar_claves_firma, firmar_datos, verificar_firma, derivar_clave, cifrar, descifrar

# CONSTANTES
PATH = "./usuarios.json"

# PARTE 1: Registro y autenticación de usuarios
def registro():

    ''' Funcion para el registro de usuarios. Comprueba que el usuario no este ya registrado, 
    requisitos para la contrasena y guarda en usuarios.json el usuario con su salt y password hasheada'''

    usuario = input("Introduce el usuario: ")
    if len(usuario) == 0 or ' ' in usuario:
        print("Error: el usuario no puede estar vacio ni contener espacios")
        return False

    try:
        with open(PATH, "r", encoding="utf-8") as f:
            usuarios = json.load(f)
        if usuario in usuarios:
            print("Usuario ya existente")
            return False
    except FileNotFoundError:
        usuarios = {}
    
    password = getpass.getpass(prompt=f'Contraseña para {usuario}: ')

    upper = False
    lower = False
    number = False
    special_char = False

    for caracter in password:
        if caracter in string.ascii_lowercase:
            lower = True
        if caracter in string.ascii_uppercase:
            upper = True
        if caracter in string.digits:
            number = True
        if caracter in string.punctuation:
            special_char = True

    if not lower or not upper or not number or not special_char or len(password) < 8:
        print("Error, la contraseña debe tener al menos 8 caracteres, un digito, un caracter especial, una letra mayuscula y una minuscula")
        return False
    
    salt = get_random_bytes(32)
    salt_boveda = get_random_bytes(32)
    privada_pem, publica_pem = generar_claves_firma(password)
    password_hash = derivar_clave(password, salt)
    usuarios[usuario] = {
        "salt": salt.hex(),
        "password_hash": password_hash.hex(),
        "salt_boveda": salt_boveda.hex(),
        "privada_pem": privada_pem,
        "publica_pem": publica_pem

    } 

    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(usuarios, f, indent=4)

    os.chmod(PATH, 0o600)

    print("Usuario registrado con exito")
    return True

def autenticacion():
    try:
        with open(PATH, "r", encoding="utf-8") as f:
            usuarios = json.load(f)
        usuario = input("Introduce el usuario: ")
        password = getpass.getpass(prompt=f'Contraseña para {usuario}: ')

        if usuario not in usuarios:
            # Se hace un PBKDF2 igualmente para tardar lo mismo y no revelar si el usuario existe
            derivar_clave(password, get_random_bytes(32))
            print("Usuario o contrasena incorrectos")
            return False, None, None, None, None, None

        salt_guardado = bytes.fromhex(usuarios[usuario]["salt"])
        hash_guardado = bytes.fromhex(usuarios[usuario]["password_hash"])

        hash_calculado = PBKDF2(password.encode("utf-8"), salt_guardado, dkLen=32, count=600000, hmac_hash_module=SHA256)

        if hmac.compare_digest(hash_guardado, hash_calculado):
            print("Usuario y contrasena correctos")
            salt_boveda = bytes.fromhex(usuarios[usuario]["salt_boveda"])
            clave_boveda = derivar_clave(password, salt_boveda)
            return True, usuario, password, clave_boveda, usuarios[usuario]["privada_pem"], usuarios[usuario]["publica_pem"]
        else:
            print("Usuario o contrasena incorrectos")
            return False, None, None, None, None, None

    except FileNotFoundError:
        print("No hay usuarios registrados")
        return False, None, None, None, None, None


#lee los usuarios y lo devuelve, necesaria para las siguientes funciones
def cargar_usuarios():
    with open(PATH, "r", encoding="utf-8") as f:
        return json.load(f)

#escribe los usuarios en el json, tambien en las siguientes
def guardar_usuarios(usuarios):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(usuarios, f, indent=4)

#realiza todos los pasos para guardar una nueva credencial
def guardar_credencial(usuario, password,clave_boveda, privada_pem):
    servicio= input("Plataforma (ej. Netflix): ").strip()
    if len(servicio)== 0:
        print("servicio no puede estar vacío")
        return
    usuario_servicio= input(f"Usuario en {servicio}: ")
    password_servicio = getpass.getpass(prompt=f"Contraseña en {servicio}: ")

    texto = json.dumps({"usuario": usuario_servicio, "password": password_servicio})
    d = cifrar(clave_boveda, texto, aad=servicio.encode("utf-8"))    #cifra la credencial
    print(f"[AES-256-GCM] credencial cifrada | nonce={d['nonce']} | tag (128 bits)={d['tag']}")

    datos = (servicio + d["nonce"] + d["ct"] + d["tag"]).encode("utf-8") #junta los datos del servicio

    try:
        d["firma"] = firmar_datos(privada_pem, password, datos) #firma con la clave
    except ValueError:
        print("Error: no se puede acceder a la clave privada")
        return

    usuarios= cargar_usuarios()
    usuarios[usuario].setdefault("credenciales", {})[servicio] = d #crea credenciales (si no existe lo crea)
    guardar_usuarios(usuarios) #escribe los cambios
    print(f"Credencial de {servicio} guardada") #confirma el guardado


def consultar_credenciales(usuario, clave_boveda, publica_pem):
    usuarios= cargar_usuarios()
    credenciales=usuarios[usuario].get("credenciales", {})
    if len(credenciales)==0:
        print("No tienes credenciales guardadas")

    for servicio, d in credenciales.items():
        print(f"\n--- {servicio} ---")
        try: # Gracias a try except si una entrada esta dañada el programa no se cierra
            #verifica la firma
            datos = (servicio + d["nonce"] + d["ct"] + d["tag"]).encode("utf-8")
            if not verificar_firma(publica_pem, datos, d["firma"]):
                print("RECHAZADA: firma invalida, la credencial ha sido modificada")
                continue

            #descifra la clave
            texto = descifrar(clave_boveda, d, aad=servicio.encode("utf-8")) #devuelve none si falla
            if texto is None:
                print("RECHAZADA: integridad comprometida (tag AES-GCM incorrecto)")
                continue

            print("[AES-256-GCM] tag verificado y credencial descifrada") #todo bien
            credencial = json.loads(texto) #conversion a json
            print(f"Usuario: {credencial['usuario']}") #muestra el usuario
            print(f"Contraseña: {credencial['password']}") #muestra la contraseña

        except (KeyError, TypeError, json.JSONDecodeError):
            print("RECHAZADA: integridad comprometida (tag AES-GCM incorrecto)")
            continue






def main():

    while True:
        print("1. Registro")
        print("2. Autenticacion")
        print("3. Salir")
        operacion = input("Bienvenido, elige una opcion: ")

        if operacion == '1':
            registro()
        elif operacion == '2':
            ok, usuario, password, clave_boveda, privada_pem, publica_pem = autenticacion()
            
            if ok is True and not verificar_segundo_factor(usuario):
                print("Segundo factor incorrecto, acceso denegado")
                ok = False
            if ok is True:
                while True:
                    print("1. Guardar credencial")
                    print("2. Consultar credenciales")
                    print("3. Cerrar sesión")
                    op = input("Elige: ")
                    if op == '1':
                        guardar_credencial(usuario, password, clave_boveda, privada_pem)
                    elif op == '2':
                        consultar_credenciales(usuario, clave_boveda, publica_pem)
                    elif op == '3':
                        break   
                    else:
                        print("Opcion no valida")
        elif operacion == '3':
            break
        else:
            print("Opcion no valida")
    print("Gracias por usar Certus")

if __name__ == "__main__":
    main()