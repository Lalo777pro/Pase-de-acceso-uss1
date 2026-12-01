# Pase temporal de acceso

API REST en Python (Flask) que genera un **código corto temporal** para entrar a la sede cuando se pierde u olvida el carnet o falla el QR.

## 🔗 Cómo acceder a la API

**URL base:** https://elpepeetesech.pythonanywhere.com/
**Publicada en:** PythonAnywhere (HTTPS, sin contraseña ni inicio de sesión)
**Repositorio:** https://github.com/Lalo777pro/Pase-de-acceso-uss1

Pega estas URL directamente en la barra de direcciones de cualquier navegador:

- Base (presenta la API y sus rutas): https://elpepeetesech.pythonanywhere.com/
- Listado de pases: https://elpepeetesech.pythonanywhere.com/pases
- Un elemento: https://elpepeetesech.pythonanywhere.com/pases/1
- Filtro: https://elpepeetesech.pythonanywhere.com/pases?estado=vigente&motivo=carnet_olvidado
- Verificar un código (el guardia): https://elpepeetesech.pythonanywhere.com/verificar/URJNFH
- Resumen: https://elpepeetesech.pythonanywhere.com/resumen

Los métodos POST, PUT, PATCH y DELETE se prueban con los ejemplos de más abajo.

## Integrantes

| Nombre completo | Sección |
|---|---|
| Eduardo Burgos | 1̷̢̢̻̫̪͔̥̦̳̬̱̹̼̫̝̊̈́͑̋̈́̅͒͌̿̈̌͆̽̐̿̊̉̋̿̑̄͋͐̾̇̈́͠ͅͅ |
| Ariel Rios | 1̷̢̢̻̫̪͔̥̦̳̬̱̹̼̫̝̊̈́͑̋̈́̅͒͌̿̈̌͆̽̐̿̊̉̋̿̑̄͋͐̾̇̈́͠ͅͅ |

## El problema

1. **¿Cuál es el problema?** En la universidad se entra escaneando el QR del carnet. Cuando el QR no funciona o el carnet no está a mano, la única alternativa es entrar dando el RUT en la portería, y ahí se forma una fila muy larga. A mi compañero de carrera Eduardo le pasa la mayoría de los días: se queda esperando entre 10 y 15 minutos en esa fila y ha llegado tarde a clases varias veces.
2. **¿A quién afecta?** A un compañero de carrera cercano (Eduardo) y, en general, a los estudiantes que tienen el mismo inconveniente con el carnet o el QR.
3. **¿Qué datos hay que guardar?** Pases temporales de acceso: código corto, alias (sin RUT ni datos reales), motivo (carnet perdido, olvidado o QR que no funciona), puerta de ingreso, horas de vigencia y cantidad de usos.
4. **¿Por qué una API?** Una app o página web permitiría al estudiante generar en segundos un pase temporal con un código corto, sin esperar en la fila del RUT. El guardia consulta ese código en `/verificar/CODIGO` desde su celular y la API le dice si da acceso, cuánto tiempo queda y cuántos usos le quedan.

## Lógica propia del problema

- **Campos calculados:** `vigente` (el pase no ha vencido y le quedan usos) y `minutos_restantes`.
- **Filtros:** `/pases?estado=vigente|vencido`, `?motivo=` y `?puerta=`.
- **Verificación para el guardia:** `GET /verificar/{codigo}` responde si da acceso, la razón (`ok`, `vencido` o `usos_agotados`), minutos y usos restantes. `POST /verificar/{codigo}` registra el ingreso y descuenta un uso.
- **Resumen:** `GET /resumen` entrega el total de pases, cuántos están vigentes y cuántos hay por motivo.

## Recurso `pases` y validaciones

| Campo | Tipo | Reglas |
|---|---|---|
| id | entero | automático |
| codigo | texto | 6 caracteres sin símbolos confusos, automático, único |
| alias | texto | obligatorio, 2 a 30 letras, sin dígitos (así no se usa el RUT) |
| motivo | categoría | obligatorio: `carnet_perdido`, `carnet_olvidado`, `qr_no_funciona` |
| puerta | categoría | obligatorio: `acceso_principal`, `acceso_norte`, `biblioteca` |
| horas_validez | entero | 1 a 12 (por defecto 4) |
| max_usos | entero | 1 a 10 (por defecto 3) |
| usos | entero | automático, parte en 0 |
| creado_en / valido_hasta | fecha (ISO 8601, UTC) | automático |
| vigente, minutos_restantes | calculados | no se envían |

## Endpoints

| Método | Ruta | Qué hace | Código |
|---|---|---|---|
| GET | `/` | Presenta la API y sus rutas | 200 |
| GET | `/pases` | Lista pases (filtros `estado`, `motivo`, `puerta`) | 200 |
| GET | `/pases/{id}` | Un pase | 200 / 404 |
| POST | `/pases` | Crea un pase y entrega su código | 201 / 400 |
| PUT | `/pases/{id}` | Reemplaza un pase | 200 / 400 / 404 |
| PATCH | `/pases/{id}` | Modifica campos | 200 / 400 / 404 |
| DELETE | `/pases/{id}` | Elimina un pase | 200 / 404 |
| GET | `/verificar/{codigo}` | ¿El código da acceso? | 200 / 404 |
| POST | `/verificar/{codigo}` | Registra un ingreso (descuenta un uso) | 200 / 404 |
| GET | `/resumen` | Estadísticas | 200 |

Cualquier método no permitido en una ruta responde **405**. Exceso de peticiones responde **429**.

## Ejemplos de uso (curl)

Las respuestas son las obtenidas al probar la API publicada.

**GET: crear y listar.** Primero el POST (201):

```bash
curl -X POST https://elpepeetesech.pythonanywhere.com/pases -H "Content-Type: application/json" -d '{"alias":"Eduardo B","motivo":"carnet_perdido","puerta":"acceso_principal"}'
```

```json
{"alias":"Eduardo B","codigo":"URJNFH","creado_en":"2026-12-01T19:44:21+00:00","horas_validez":4,"id":1,"max_usos":3,"minutos_restantes":240,"motivo":"carnet_perdido","puerta":"acceso_principal","usos":0,"valido_hasta":"2026-12-01T23:44:21+00:00","vigente":true}
```

**GET (200):** listar pases

```bash
curl https://elpepeetesech.pythonanywhere.com/pases
```

```json
{"pases":[{"alias":"Ariel R","codigo":"QCG9ZB","creado_en":"2026-12-01T19:44:29+00:00","horas_validez":4,"id":2,"max_usos":3,"minutos_restantes":239,"motivo":"qr_no_funciona","puerta":"biblioteca","usos":0,"valido_hasta":"2026-12-01T23:44:29+00:00","vigente":true},{"alias":"Eduardo B","codigo":"URJNFH","creado_en":"2026-12-01T19:44:21+00:00","horas_validez":4,"id":1,"max_usos":3,"minutos_restantes":239,"motivo":"carnet_perdido","puerta":"acceso_principal","usos":0,"valido_hasta":"2026-12-01T23:44:21+00:00","vigente":true}],"total":2}
```

**PUT (200):** reemplazar el pase 1

```bash
curl -X PUT https://elpepeetesech.pythonanywhere.com/pases/1 -H "Content-Type: application/json" -d '{"alias":"Eduardo B","motivo":"carnet_olvidado","puerta":"acceso_norte"}'
```

```json
{"alias":"Eduardo B","codigo":"URJNFH","creado_en":"2026-12-01T19:44:21+00:00","horas_validez":4,"id":1,"max_usos":3,"minutos_restantes":240,"motivo":"carnet_olvidado","puerta":"acceso_norte","usos":0,"valido_hasta":"2026-12-01T23:44:39+00:00","vigente":true}
```

**PATCH (200):** modificar solo `max_usos` del pase 1

```bash
curl -X PATCH https://elpepeetesech.pythonanywhere.com/pases/1 -H "Content-Type: application/json" -d '{"max_usos":5}'
```

```json
{"alias":"Eduardo B","codigo":"URJNFH","creado_en":"2026-12-01T19:44:21+00:00","horas_validez":4,"id":1,"max_usos":5,"minutos_restantes":239,"motivo":"carnet_olvidado","puerta":"acceso_norte","usos":0,"valido_hasta":"2026-12-01T23:44:39+00:00","vigente":true}
```

**DELETE (200):** eliminar el pase 2

```bash
curl -X DELETE https://elpepeetesech.pythonanywhere.com/pases/2
```

```json
{"mensaje":"Pase eliminado."}
```

> El pase 2 ya fue eliminado al probar. Para repetir el DELETE, crea otro pase con el POST y usa el `id` que devuelva.

**Error 400:** alias con dígitos

```bash
curl -X POST https://elpepeetesech.pythonanywhere.com/pases -H "Content-Type: application/json" -d '{"alias":"Eduardo123","motivo":"carnet_perdido","puerta":"acceso_principal"}'
```

```json
{"error":"alias debe tener 2 a 30 letras, sin digitos (no uses RUT ni datos reales)."}
```

**Error 405:** método no permitido

```bash
curl -X DELETE https://elpepeetesech.pythonanywhere.com/pases
```

```json
{"error":"Metodo no permitido en esta ruta."}
```

## Seguridad

- **Límite de peticiones:** 60 por minuto en general, 10 por minuto para crear pases y 20 por minuto para modificar o eliminar. Al excederlo responde 429. Evita que alguien sature el servicio.
- **Topes de datos:** máximo 500 pases almacenados, cuerpo de la petición de hasta 2 KB, alias de hasta 30 caracteres, validez de hasta 12 horas y hasta 10 usos. Así nadie puede llenar la base de datos.
- **Validación:** se revisan tipos, rangos, categorías y campos no permitidos, y se responde 400 con un mensaje claro.
- **Privacidad:** el alias no admite dígitos para evitar que se publique un RUT. Los datos de ejemplo son ficticios.
- **Errores sin detalles internos:** todos los errores salen en JSON con mensajes genéricos.
- **Sin secretos:** el repositorio no contiene contraseñas, tokens ni claves.
- **Códigos seguros:** se generan con `secrets` y un alfabeto sin caracteres confusos.

## Cómo ejecutarla

**En local:**

```bash
git clone https://github.com/Lalo777pro/Pase-de-acceso-uss1.git
cd Pase-de-acceso-uss1
python -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Queda en http://127.0.0.1:5000/. La base SQLite (`pases.db`) se crea sola al iniciar.

**Publicarla en PythonAnywhere:**

1. En una consola Bash: clonar el repositorio, crear el entorno virtual con `python3.10 -m venv venv` e instalar con `pip install -r requirements.txt`.
2. En la pestaña **Web**: *Add a new web app* → *Manual configuration* → Python 3.10.
3. En **Virtualenv** poner la ruta `/home/USUARIO/Pase-de-acceso-uss1/venv`.
4. Editar el **WSGI configuration file** con:

```python
import sys
ruta = "/home/USUARIO/Pase-de-acceso-uss1"
if ruta not in sys.path:
    sys.path.insert(0, ruta)

from app import app as application
```

5. Pulsar **Reload** y abrir `https://USUARIO.pythonanywhere.com/`.

**Estructura del repositorio:**

```
Pase-de-acceso-uss1/
├── app.py             # API Flask
├── requirements.txt   # Flask y Flask-Limiter
├── README.md          # Este documento
└── .gitignore
```
