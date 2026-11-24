from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
import getpass
import string
import json
from Crypto.Hash import SHA256
import os
import hmac
from cripto import generar_claves_firma, firmar_datos, verificar_firma, derivar_clave, cifrar, descifrar

# CONSTANTES
PATH = "./usuarios.json"

# PARTE 1: Registro y autenticación de usuarios
def registro():

    ''' Funcion para el registro de usuarios. Comprueba que el usuario no este ya registrado, 
    requisitos para la contrasena y guarda en usuarios.json el usuario con su salt y password hasheada'''

    usuario = input("Introduce el usuario: ")
    if len(usuario) == 0 or ' ' in usuario:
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

    password_hash = PBKDF2(password, salt, dkLen=32, count=600000, hmac_hash_module=SHA256)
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
            print("Usuario o contrasena incorrectos")
            return False, None, None, None

        salt_guardado = bytes.fromhex(usuarios[usuario]["salt"])
        hash_guardado = bytes.fromhex(usuarios[usuario]["password_hash"])

        hash_calculado = PBKDF2(password, salt_guardado, dkLen=32, count=600000, hmac_hash_module=SHA256)

        if hmac.compare_digest(hash_guardado, hash_calculado):
            print("Usuario y contrasena correctos")
            salt_boveda = bytes.fromhex(usuarios[usuario]["salt_boveda"])
            clave_boveda = derivar_clave(password, salt_boveda)
            return True, usuario, password, clave_boveda, usuarios[usuario]["privada_pem"], usuarios[usuario]["publica_pem"]
        else:
            print("Usuario o contrasena incorrectos")
            return False, None, None, None

    except FileNotFoundError:
        print("No hay usuarios registrados")
        return False, None, None, None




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
            
            if ok is True:        
                while True:
                    print("1. Guardar credencial")
                    print("2. Consultar credenciales")
                    print("3. Cerrar sesión")
                    op = input("Elige: ")
                    if op == '3':
                        break   
        elif operacion == '3':
            break
    
    print("Gracias por usar Celerus")

if __name__ == "__main__":
    main()