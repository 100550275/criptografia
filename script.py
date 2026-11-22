from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
import getpass
import string
import json
from Crypto.Hash import SHA256
import os
import hmac
from Crypto.PublicKey import ECC
from Crypto.Signature import DSS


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
    password_hash = PBKDF2(password, salt, dkLen=32, count=600000, hmac_hash_module=SHA256)
    usuarios[usuario] = {
        "salt": salt.hex(),
        "password_hash": password_hash.hex()
    } 

    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(usuarios, f, indent=4)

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
            return False

        salt_guardado = bytes.fromhex(usuarios[usuario]["salt"])
        hash_guardado = bytes.fromhex(usuarios[usuario]["password_hash"])

        hash_calculado = PBKDF2(password, salt_guardado, dkLen=32, count=600000, hmac_hash_module=SHA256)

        if hmac.compare_digest(hash_guardado, hash_calculado):
            print("Usuario y contrasena correctos")
            return True, usuario
        else:
            print("Usuario o contrasena incorrectos")
            return False

    except FileNotFoundError:
        print("No hay usuarios registrados")
        return False


# PARTE 4: Generación/verificación de firma digital

def generar_claves_firma(passphrase):
    key = ECC.generate(curve='P-256')
    privada_pem = key.export_key(format='PEM', passphrase=passphrase, protection='PBKDF2WithHMAC-SHA512AndAES256-CBC')
    publica_pem = key.public_key().export_key(format='PEM')
    return privada_pem, publica_pem

def firmar_datos(clave_privada_pem, passphrase, datos_bytes):
    clave_privada = ECC.import_key(clave_privada_pem, passphrase=passphrase)
    h = SHA256.new(datos_bytes)
    signer = DSS.new(clave_privada, 'fips-186-3')
    firma = signer.sign(h)
    print("Firma generada correctamente (ECDSA P-256, 256 bits)")
    return firma.hex()

def verificar_firma(publica_pem, datos_bytes, firma_hex):
    clave_publica = ECC.import_key(publica_pem)
    h = SHA256.new(datos_bytes)
    verifier = DSS.new(clave_publica, 'fips-186-3')
    try:
        verifier.verify(h, bytes.fromhex(firma_hex))
        print("Verificacion realizada correctamente (ECDSA P-256, 256 bits)")
        return True
    
    except ValueError:
        return False


def main():
    print("1. Registro")
    print("2. Autenticacion")
    operacion = input("Bienvenido, elige una opcion: ")
    
    if operacion == '1':
        registro()
    elif operacion == '2':
        autenticacion()

if __name__ == "__main__":
    main()