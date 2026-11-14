from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
import getpass
import string
import json
from Crypto.Hash import SHA256
import os

# CONSTANTES
PATH = "./usuarios.json"


def registro():
    # Funcion para el registro de usuarios. Comprueba que el usuario no este ya registrado, requisitos para la contrasena y guarda en usuarios.json el usuario con su salt y password hasheada

    usuario = input("Introduce el usuario: ")
    if len(usuario) == 0 or ' ' in usuario:
        return -1 

    try:
        with open(PATH, "r", encoding="utf-8") as f:
            usuarios = json.load(f)
        if usuario in usuarios:
            print("Usuario ya existente")
            return -1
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
        return -1
    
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


def main():
    registro()

if __name__ == "__main__":
    main()