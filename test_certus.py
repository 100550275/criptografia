"""Pruebas automaticas de Certus. Ejecutar desde la carpeta criptografia con:  python -m pytest -v"""
import json
import time

import pytest

import cripto
import dos_factores
import script

PASSWORD = "Prueba#123"   # contraseña maestra valida que usan todas las pruebas

# Se ejecuta antes de CADA prueba: la mueve a una carpeta temporal vacia (asi nunca toca
# el usuarios.json real) y borra los codigos 2FA pendientes de pruebas anteriores
@pytest.fixture(autouse=True)
def carpeta_temporal(tmp_path, monkeypatch):
    """Cada prueba trabaja en una carpeta vacia: nunca toca el usuarios.json real."""
    monkeypatch.chdir(tmp_path)
    dos_factores._pendientes.clear()


# Sustituye input() y getpass() para que devuelvan las respuestas indicadas, en orden,
# como si el usuario las escribiera en el teclado
def teclear(monkeypatch, *respuestas):
    """Simula lo que el usuario escribiria en input() y getpass()."""
    cola = list(respuestas)
    monkeypatch.setattr("builtins.input", lambda prompt="": cola.pop(0))
    monkeypatch.setattr("getpass.getpass", lambda prompt="": cola.pop(0))


# Registra un usuario llamando a registro() de script.py y devuelve True/False
def registrar(monkeypatch, usuario="ana", password=PASSWORD):
    teclear(monkeypatch, usuario, password)
    return script.registro()


# Cifrado

# Cifra un texto y comprueba que al descifrarlo con la misma clave se recupera el original
def test_cifrar_y_descifrar():
    clave = cripto.derivar_clave(PASSWORD, b"s" * 32)
    assert cripto.descifrar(clave, cripto.cifrar(clave, "secreto")) == "secreto"


# Cambia un caracter del texto cifrado (ct), del tag o del nonce y comprueba que AES-GCM
# lo detecta y descifrar() devuelve None (se ejecuta 3 veces, una por campo)
@pytest.mark.parametrize("campo", ["ct", "tag", "nonce"])
def test_descifrar_rechaza_datos_modificados(campo):
    clave = cripto.derivar_clave(PASSWORD, b"s" * 32)
    d = cripto.cifrar(clave, "secreto")
    d[campo] = ("1" if d[campo][0] != "1" else "2") + d[campo][1:]
    assert cripto.descifrar(clave, d) is None


# Cifra con una contraseña y intenta descifrar con otra: debe fallar (devuelve None)
def test_descifrar_con_clave_incorrecta():
    d = cripto.cifrar(cripto.derivar_clave(PASSWORD, b"s" * 32), "secreto")
    assert cripto.descifrar(cripto.derivar_clave("Otra#1234", b"s" * 32), d) is None


# Firma

# Firma unos datos: la firma se acepta con los datos originales y se rechaza
# si se cambia aunque sea una letra ("datos" -> "datoz")
def test_firma_valida_y_datos_modificados():
    privada, publica = cripto.generar_claves_firma(PASSWORD)
    firma = cripto.firmar_datos(privada, PASSWORD, b"datos")
    assert cripto.verificar_firma(publica, b"datos", firma) is True
    assert cripto.verificar_firma(publica, b"datoz", firma) is False


# Registro y autenticacion

# Un registro valido funciona y la contraseña NO aparece en claro dentro de usuarios.json
# (solo se guarda su hash PBKDF2)
def test_registro_correcto_no_guarda_la_contrasena(monkeypatch):
    assert registrar(monkeypatch) is True
    contenido = open("usuarios.json", encoding="utf-8").read()
    assert PASSWORD not in contenido


# Rechaza contraseñas que no cumplen la politica: muy corta, sin mayuscula, sin minuscula,
# sin numero y sin simbolo (se ejecuta 5 veces, una por contraseña)
@pytest.mark.parametrize("password", ["corta1!", "sinmayus1!", "SINMINUS1!", "SinNumero!", "SinSimbolo1"])
def test_registro_rechaza_contrasenas_debiles(monkeypatch, password):
    assert registrar(monkeypatch, password=password) is False


# Rechaza un nombre de usuario vacio o con espacios
@pytest.mark.parametrize("usuario", ["", "ana lopez"])
def test_registro_rechaza_usuario_invalido(monkeypatch, usuario):
    teclear(monkeypatch, usuario)
    assert script.registro() is False


# No deja registrar dos veces el mismo usuario
def test_registro_rechaza_usuario_repetido(monkeypatch):
    registrar(monkeypatch)
    assert registrar(monkeypatch) is False


# Con usuario y contraseña correctos, autenticacion() devuelve True
def test_login_correcto(monkeypatch):
    registrar(monkeypatch)
    teclear(monkeypatch, "ana", PASSWORD)
    assert script.autenticacion()[0] is True


# Con contraseña incorrecta o con un usuario que no existe, el login falla y en los dos
# casos sale el MISMO mensaje, para no revelar que usuarios estan registrados
@pytest.mark.parametrize("usuario,password", [("ana", "Mala#1234"), ("pepe", PASSWORD)])
def test_login_incorrecto(monkeypatch, capsys, usuario, password):
    registrar(monkeypatch)
    teclear(monkeypatch, usuario, password)
    assert script.autenticacion()[0] is False
    # Mismo mensaje si el usuario no existe o la contrasena es mala (no revela usuarios)
    assert "Usuario o contrasena incorrectos" in capsys.readouterr().out


# Segundo factor

# El codigo correcto se acepta, pero solo una vez: si se vuelve a usar se rechaza
def test_codigo_correcto():
    dos_factores.enviar_codigo("ana")
    codigo = dos_factores._pendientes["ana"]["codigo"]
    assert dos_factores.comprobar_codigo("ana", codigo) is True
    assert dos_factores.comprobar_codigo("ana", codigo) is False   # un solo uso


# Tras 3 codigos incorrectos el codigo queda anulado y ya no vale ni el correcto
def test_tres_codigos_incorrectos_bloquean():
    dos_factores.enviar_codigo("ana")
    codigo = dos_factores._pendientes["ana"]["codigo"]
    malo = "000000" if codigo != "000000" else "111111"
    for _ in range(3):
        assert dos_factores.comprobar_codigo("ana", malo) is False
    assert dos_factores.comprobar_codigo("ana", codigo) is False   # ya no vale ni el bueno


# Simula que han pasado 5 minutos y 1 segundo: el codigo ha caducado y se rechaza
def test_codigo_caducado(monkeypatch):
    dos_factores.enviar_codigo("ana")
    codigo = dos_factores._pendientes["ana"]["codigo"]
    ahora = time.time()
    monkeypatch.setattr(dos_factores.time, "time", lambda: ahora + 301)   # 5 minutos y 1 segundo despues
    assert dos_factores.comprobar_codigo("ana", codigo) is False


# Manipulacion de usuarios.json

# Ayuda: registra a "ana", inicia sesion y guarda una credencial de Netflix cifrada y firmada
def guardar_netflix(monkeypatch):
    registrar(monkeypatch)
    teclear(monkeypatch, "ana", PASSWORD)
    _, usuario, password, clave, privada, publica = script.autenticacion()
    teclear(monkeypatch, "Netflix", "ana@mail.com", "SerieFav!9")
    script.guardar_credencial(usuario, password, clave, privada)
    return clave, publica


# Ayuda: simula un atacante que cambia el primer caracter de un campo de usuarios.json
# (de la credencial de Netflix o, con en_credencial=False, de los datos del usuario)
def modificar_json(campo, en_credencial=True):
    usuarios = json.load(open("usuarios.json", encoding="utf-8"))
    obj = usuarios["ana"]["credenciales"]["Netflix"] if en_credencial else usuarios["ana"]
    obj[campo] = ("1" if obj[campo][0] != "1" else "2") + obj[campo][1:]
    json.dump(usuarios, open("usuarios.json", "w", encoding="utf-8"))


# Una credencial sin tocar se verifica, se descifra y muestra su contraseña original
def test_credencial_intacta_se_descifra(monkeypatch, capsys):
    clave, publica = guardar_netflix(monkeypatch)
    script.consultar_credenciales("ana", clave, publica)
    assert "Contraseña: SerieFav!9" in capsys.readouterr().out


# Si se modifica la firma, el texto cifrado, el tag o el nonce en usuarios.json, la firma
# ECDSA no cuadra: la credencial se rechaza y su contraseña nunca se muestra
# (se ejecuta 4 veces, una por campo)
@pytest.mark.parametrize("campo", ["firma", "ct", "tag", "nonce"])
def test_credencial_manipulada_se_rechaza(monkeypatch, capsys, campo):
    clave, publica = guardar_netflix(monkeypatch)
    modificar_json(campo)
    script.consultar_credenciales("ana", clave, publica)
    salida = capsys.readouterr().out
    assert "RECHAZADA: firma invalida" in salida
    assert "SerieFav!9" not in salida


# Si se modifica salt_boveda, al entrar se deriva una clave distinta: la firma sigue siendo
# valida, pero AES-GCM detecta que la clave no es la correcta (tag incorrecto) y rechaza
def test_salt_boveda_manipulado_falla_aes_gcm(monkeypatch, capsys):
    guardar_netflix(monkeypatch)
    modificar_json("salt_boveda", en_credencial=False)
    teclear(monkeypatch, "ana", PASSWORD)
    _, _, _, clave, _, publica = script.autenticacion()
    capsys.readouterr()
    script.consultar_credenciales("ana", clave, publica)
    assert "RECHAZADA: integridad comprometida" in capsys.readouterr().out


# Cifrar dos veces el mismo texto genera nonces y textos cifrados distintos,
# y cambiar el AAD (nombre del servicio) provoca que descifrar() devuelva None
def test_no_repeticion_y_aad():
    clave = cripto.derivar_clave(PASSWORD, b"s" * 32)
    d1 = cripto.cifrar(clave, "secreto", aad=b"Netflix")
    d2 = cripto.cifrar(clave, "secreto", aad=b"Netflix")
    assert d1["nonce"] != d2["nonce"]
    assert d1["ct"] != d2["ct"]
    assert cripto.descifrar(clave, d1, aad=b"Netflix") == "secreto"
    assert cripto.descifrar(clave, d1, aad=b"Gmail") is None