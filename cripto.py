from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Hash import SHA256


def derivar_clave(password, salt):
    # Primero se pasa la contraseña a bytes, sacamos bytes aleatorios con salt, definimos la longitud de salida
    # de la clave (32 bytes) y se repite el calculo 600k veces
    return PBKDF2(password.encode("utf-8"), salt, dkLen=32, count=600000, hmac_hash_module=SHA256)

def cifrar(clave, texto):
    nonce = get_random_bytes(12)                    # num. de 12 bytes aleatorios distinto en cada cifrado
    cipher = AES.new(clave, AES.MODE_GCM, nonce=nonce)  # crea un aes con la clave y el nonce aleatorio
    ct, tag = cipher.encrypt_and_digest(texto.encode("utf-8"))  #ct (texto cifrado), tag (huella calculada sobre el cifrado)
    return {"nonce": nonce.hex(), "ct": ct.hex(), "tag": tag.hex()}   # guarda los datos en el json (d)

def descifrar(clave, d):
    cipher = AES.new(clave, AES.MODE_GCM, nonce=bytes.fromhex(d["nonce"])) #crea el aes con la clave y el nonce utilizado al cifrar
    # Si algo se ha modificado, lanza ValueError("MAC check failed")
    return cipher.decrypt_and_verify(bytes.fromhex(d["ct"]), bytes.fromhex(d["tag"])).decode("utf-8") # descifra y comprueba que no hubo modificaciones










if __name__ == "__main__":
    salt = get_random_bytes(16)
    k = derivar_clave("Prueba123!", salt)
    d = cifrar(k, "hola")
    print("[AES-256-GCM] cifrado:", d)
    print("[AES-256-GCM] descifrado:", descifrar(k, d))