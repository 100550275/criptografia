# Certus - Gestor de credenciales cifrado

Práctica final de Criptografía y Seguridad Informática (UC3M).

Aplicación de consola que permite a cada usuario guardar las credenciales de sus
servicios (usuario y contraseña de Gmail, Netflix, etc.) cifradas y firmadas.

## Requisitos
- Python 3.10 o superior
- pycryptodome 4.4.0
- pytest 9.2.0

## Instalación (desde un entorno limpio)
```bash
pip install -r requirements.txt
```

## Ejecución
```bash
python script.py
python -m pytest -v
```

Pruebas de cifrado autenticado (AES-GCM con datos manipulados y contraseña incorrecta):
```bash
python cripto.py
```

## Interfaz gráfica (opcional)
`interfaz/interfaz.html` ejecuta **el mismo** `script.py` y `cripto.py` dentro del navegador con
[Pyodide](https://pyodide.org) (Python compilado a WebAssembly). No añade código Python:
solo sustituye `input()`/`getpass()` por los formularios y muestra lo que imprime `print()`.

**Para abrirla, haz doble clic en `Abrir Certus.bat`** (Windows). Arranca un servidor local con Python,
accesible solo desde el propio equipo, y abre `http://localhost:8000/interfaz/interfaz.html` en el navegador.
Para cerrarla, cierra la ventana negra. La primera carga necesita internet (descarga Pyodide).

El HTML no se puede abrir directamente con doble clic porque el navegador no deja leer los `.py` desde un
archivo local. Sin el `.bat`, desde la carpeta del proyecto (`criptografia`):
```bash
python -m http.server 8000
```
y abrir `http://localhost:8000/interfaz/interfaz.html`.

- El inicio de sesión tiene **verificación en dos pasos** (`dos_factores.py`): tras la contraseña aparece un móvil
  simulado con el código de un solo uso. En una versión real llegaría por SMS o correo, lo que requiere servicios
  externos y contraseñas de aplicación de Google.
- En el navegador se usa pycryptodome 3.20.0, la versión que incluye Pyodide 0.26.4.
- `usuarios.json` se guarda en el almacenamiento del navegador (no en la carpeta). Desde la
  consola inferior se puede ver, editar (para pruebas de manipulación) y descargar.
- La guía de marca está en `interfaz/marca/guia-de-marca.html`.

## Estructura
- `script.py`: aplicación (menús, registro, login, guardar y consultar credenciales).
- `cripto.py`: operaciones criptográficas (PBKDF2, AES-256-GCM, firma ECDSA P-256).
- `usuarios.json`: se crea al registrar el primer usuario. No se incluye en el repositorio.
- `interfaz/`: interfaz gráfica (`interfaz.html`, `css/`, `js/`, `marca/` con logo, patrón y guía de marca, `img/` con el marco del móvil).
- `dos_factores.py`: segundo factor de autenticación (código de 6 dígitos, 5 minutos, 3 intentos).
- `Abrir Certus.bat`: abre la interfaz gráfica con doble clic.
- `test_certus.py`: 28 pruebas automáticas

## Criptografía utilizada
| Función | Algoritmo y parámetros |
|---|---|
| Almacenamiento de contraseñas | PBKDF2-HMAC-SHA256, 600.000 iteraciones, sal aleatoria de 32 bytes |
| Clave de cifrado | Derivada de la contraseña con PBKDF2 y una sal distinta (no se almacena) |
| Cifrado e integridad | AES-256-GCM, nonce aleatorio de 12 bytes, tag de 128 bits |
| Firma digital | ECDSA con curva P-256 y SHA-256 (FIPS 186-3) |
| Protección de la clave privada | PKCS#8 cifrado con PBKDF2-HMAC-SHA512 + AES-256-CBC |