from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Hash import SHA256
from Crypto.PublicKey import ECC
from Crypto.Signature import DSS

def derivar_clave(password, salt):
    # Primero se pasa la contraseña a bytes, sacamos bytes aleatorios con salt, definimos la longitud de salida
    # de la clave (32 bytes) y se repite el calculo 600k veces
    return PBKDF2(password.encode("utf-8"), salt, dkLen=32, count=600000, hmac_hash_module=SHA256)

def cifrar(clave, texto, aad=b""):
    nonce = get_random_bytes(12)                    # num. de 12 bytes aleatorios distinto en cada cifrado
    cipher = AES.new(clave, AES.MODE_GCM, nonce=nonce)  # crea un aes con la clave y el nonce aleatorio
    cipher.update(aad) # AAD
    ct, tag = cipher.encrypt_and_digest(texto.encode("utf-8"))  #ct (texto cifrado), tag (huella calculada sobre el cifrado)
    return {"nonce": nonce.hex(), "ct": ct.hex(), "tag": tag.hex()}   # guarda los datos en el json (d)

def descifrar(clave, d, aad=b""):
    try:
        cipher = AES.new(clave, AES.MODE_GCM, nonce=bytes.fromhex(d["nonce"])) #crea el aes con la clave y el nonce utilizado al cifrar
        cipher.update(aad) # AAD
        return cipher.decrypt_and_verify(bytes.fromhex(d["ct"]), bytes.fromhex(d["tag"])).decode("utf-8") # descifra y comprueba que no hubo modificaciones
    # Si algo se ha modificado, lanza ValueError("MAC check failed")
    except (ValueError, KeyError, TypeError):
        return None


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







if __name__ == "__main__":
    # Pruebas de AES-256-GCM (se ejecutan solo con: python cripto.py)
    salt = get_random_bytes(16)
    k = derivar_clave("Prueba123!", salt)
    d = cifrar(k, "hola")
    print("[AES-256-GCM] cifrado:", d)
    print("Prueba 1 - descifrado correcto:", descifrar(k, d))

    # Prueba 2: se cambia el primer byte del texto cifrado
    d_mal = dict(d)
    d_mal["ct"] = ("00" if d["ct"][:2] != "00" else "11") + d["ct"][2:]
    print("Prueba 2 - ct modificado:", descifrar(k, d_mal))        # debe dar None

    # Prueba 3: se cambia el primer byte del tag
    d_mal = dict(d)
    d_mal["tag"] = ("00" if d["tag"][:2] != "00" else "11") + d["tag"][2:]
    print("Prueba 3 - tag modificado:", descifrar(k, d_mal))       # debe dar None

    # Prueba 4: contraseña incorrecta -> clave distinta
    k_mala = derivar_clave("Otra123!", salt)
    print("Prueba 4 - contraseña incorrecta:", descifrar(k_mala, d))   # debe dar None