"""API REST: Pase temporal de acceso (carnet perdido / QR que falla)."""
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pases.db")
MOTIVOS = ("carnet_perdido", "carnet_olvidado", "qr_no_funciona")
PUERTAS = ("acceso_principal", "acceso_norte", "biblioteca")
MAX_REGISTROS = 500
ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin caracteres confusos
RE_ALIAS = re.compile(r"^[A-Za-zÁÉÍÓÚáéíóúÑñ ._-]{2,30}$")  # sin digitos: evita RUT
RE_CODIGO = re.compile(r"^[A-Z2-9]{6}$")

app = Flask(__name__)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 2048  # tope de tamano del cuerpo
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
limiter = Limiter(get_remote_address, app=app,
                  default_limits=["60 per minute"], storage_uri="memory://")
# ---------- Base de datos ----------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def cerrar(_):
    conn = g.pop("db", None)
    if conn:
        conn.close()
def iniciar_bd():
    with sqlite3.connect(DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS pases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            alias TEXT NOT NULL,
            motivo TEXT NOT NULL,
            puerta TEXT NOT NULL,
            horas_validez INTEGER NOT NULL,
            max_usos INTEGER NOT NULL,
            usos INTEGER NOT NULL DEFAULT 0,
            creado_en TEXT NOT NULL,
            valido_hasta TEXT NOT NULL)""")
iniciar_bd()
# ---------- Utilidades ----------
def ahora():
    return datetime.now(timezone.utc).replace(microsecond=0)
def salida(r):
    seg = (datetime.fromisoformat(r["valido_hasta"]) - ahora()).total_seconds()
    return {
        "id": r["id"], "codigo": r["codigo"], "alias": r["alias"],
        "motivo": r["motivo"], "puerta": r["puerta"],
        "horas_validez": r["horas_validez"], "max_usos": r["max_usos"],
        "usos": r["usos"], "creado_en": r["creado_en"],
        "valido_hasta": r["valido_hasta"],
        "vigente": seg > 0 and r["usos"] < r["max_usos"],
        "minutos_restantes": max(0, int(seg // 60)),
    }
def es_entero(v, minimo, maximo):
    return type(v) is int and minimo <= v <= maximo
def validar(d, completo=True):
    """Devuelve (datos_limpios, error)."""
    if not isinstance(d, dict):
        return None, "El cuerpo debe ser un objeto JSON valido."
    if set(d) - {"alias", "motivo", "puerta", "horas_validez", "max_usos"}:
        return None, "Se enviaron campos no permitidos."
    if completo:
        faltan = [c for c in ("alias", "motivo", "puerta") if c not in d]
        if faltan:
            return None, "Faltan campos obligatorios: " + ", ".join(faltan) + "."
        d = {"horas_validez": 4, "max_usos": 3, **d}
    if not d:
        return None, "No se envio ningun campo para modificar."
    if "alias" in d and not (isinstance(d["alias"], str) and RE_ALIAS.match(d["alias"])):
        return None, "alias debe tener 2 a 30 letras, sin digitos (no uses RUT ni datos reales)."
    if "motivo" in d and d["motivo"] not in MOTIVOS:
        return None, "motivo debe ser uno de: " + ", ".join(MOTIVOS) + "."
    if "puerta" in d and d["puerta"] not in PUERTAS:
        return None, "puerta debe ser una de: " + ", ".join(PUERTAS) + "."
    if "horas_validez" in d and not es_entero(d["horas_validez"], 1, 12):
        return None, "horas_validez debe ser un entero entre 1 y 12."
    if "max_usos" in d and not es_entero(d["max_usos"], 1, 10):
        return None, "max_usos debe ser un entero entre 1 y 10."
    return d, None
def buscar(id_):
    return db().execute("SELECT * FROM pases WHERE id=?", (id_,)).fetchone()
def error(msg, codigo):
    return jsonify({"error": msg}), codigo
# ---------- Rutas ----------
@app.get("/")
def inicio():
    return jsonify({
        "api": "Pase temporal de acceso",
        "descripcion": "Codigo corto para ingresar a la sede cuando se pierde u olvida el carnet o falla el QR.",
        "rutas": {
            "GET /pases": "lista (filtros: ?estado=vigente|vencido, ?motivo=, ?puerta=)",
            "GET /pases/<id>": "un pase",
            "POST /pases": "crea un pase y entrega su codigo",
            "PUT /pases/<id>": "reemplaza un pase",
            "PATCH /pases/<id>": "modifica campos",
            "DELETE /pases/<id>": "elimina un pase",
            "GET /verificar/<codigo>": "el guardia consulta si el codigo da acceso",
            "POST /verificar/<codigo>": "registra un ingreso (descuenta un uso)",
            "GET /resumen": "estadisticas",
        },
        "motivos": MOTIVOS, "puertas": PUERTAS,
    })
@app.get("/pases")
def listar():
    q, p = "SELECT * FROM pases WHERE 1=1", []
    for campo in ("motivo", "puerta"):
        v = request.args.get(campo)
        if v:
            q += f" AND {campo}=?"
            p.append(v)
    filas = [salida(r) for r in db().execute(q + " ORDER BY id DESC", p)]
    estado = request.args.get("estado")
    if estado == "vigente":
        filas = [f for f in filas if f["vigente"]]
    elif estado == "vencido":
        filas = [f for f in filas if not f["vigente"]]
    return jsonify({"total": len(filas), "pases": filas})
@app.get("/pases/<int:id_>")
def obtener(id_):
    r = buscar(id_)
    return jsonify(salida(r)) if r else error("Pase no encontrado.", 404)
@app.post("/pases")
@limiter.limit("10 per minute")
def crear():
    d, err = validar(request.get_json(silent=True))
    if err:
        return error(err, 400)
    c = db()
    if c.execute("SELECT COUNT(*) FROM pases").fetchone()[0] >= MAX_REGISTROS:
        return error("Se alcanzo el maximo de pases almacenados.", 409)
    t = ahora()
    for _ in range(5):
        codigo = "".join(secrets.choice(ALFABETO) for _ in range(6))
        try:
            cur = c.execute(
                "INSERT INTO pases (codigo, alias, motivo, puerta, horas_validez, max_usos, creado_en, valido_hasta)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (codigo, d["alias"], d["motivo"], d["puerta"], d["horas_validez"], d["max_usos"],
                 t.isoformat(), (t + timedelta(hours=d["horas_validez"])).isoformat()))
            c.commit()
            return jsonify(salida(buscar(cur.lastrowid))), 201
        except sqlite3.IntegrityError:
            continue
    return error("No se pudo generar el codigo, intenta de nuevo.", 500)
@app.put("/pases/<int:id_>")
@limiter.limit("20 per minute")
def reemplazar(id_):
    r = buscar(id_)
    if not r:
        return error("Pase no encontrado.", 404)
    d, err = validar(request.get_json(silent=True))
    if err:
        return error(err, 400)
    t = ahora()
    c = db()
    c.execute("UPDATE pases SET alias=?, motivo=?, puerta=?, horas_validez=?, max_usos=?, usos=0, valido_hasta=? WHERE id=?",
              (d["alias"], d["motivo"], d["puerta"], d["horas_validez"], d["max_usos"],
               (t + timedelta(hours=d["horas_validez"])).isoformat(), id_))
    c.commit()
    return jsonify(salida(buscar(id_)))
@app.patch("/pases/<int:id_>")
@limiter.limit("20 per minute")
def modificar(id_):
    r = buscar(id_)
    if not r:
        return error("Pase no encontrado.", 404)
    d, err = validar(request.get_json(silent=True), completo=False)
    if err:
        return error(err, 400)
    nuevo = {k: r[k] for k in ("alias", "motivo", "puerta", "horas_validez", "max_usos", "valido_hasta")}
    nuevo.update(d)
    if "horas_validez" in d:  # renueva desde ahora
        nuevo["valido_hasta"] = (ahora() + timedelta(hours=d["horas_validez"])).isoformat()
    c = db()
    c.execute("UPDATE pases SET alias=?, motivo=?, puerta=?, horas_validez=?, max_usos=?, valido_hasta=? WHERE id=?",
              (nuevo["alias"], nuevo["motivo"], nuevo["puerta"], nuevo["horas_validez"],
               nuevo["max_usos"], nuevo["valido_hasta"], id_))
    c.commit()
    return jsonify(salida(buscar(id_)))
@app.delete("/pases/<int:id_>")
@limiter.limit("20 per minute")
def eliminar(id_):
    if not buscar(id_):
        return error("Pase no encontrado.", 404)
    c = db()
    c.execute("DELETE FROM pases WHERE id=?", (id_,))
    c.commit()
    return jsonify({"mensaje": "Pase eliminado."})
def evaluar(r):
    s = salida(r)
    if s["minutos_restantes"] == 0:
        razon = "vencido"
    elif r["usos"] >= r["max_usos"]:
        razon = "usos_agotados"
    else:
        razon = "ok"
    return {"acceso": razon == "ok", "razon": razon, "alias": r["alias"],
            "puerta": r["puerta"], "minutos_restantes": s["minutos_restantes"],
            "usos_restantes": max(0, r["max_usos"] - r["usos"])}
def pase_por_codigo(codigo):
    codigo = codigo.upper()
    if not RE_CODIGO.match(codigo):
        return None
    return db().execute("SELECT * FROM pases WHERE codigo=?", (codigo,)).fetchone()
@app.get("/verificar/<codigo>")
def verificar(codigo):
    r = pase_por_codigo(codigo)
    return jsonify(evaluar(r)) if r else error("Codigo no encontrado.", 404)
@app.post("/verificar/<codigo>")
@limiter.limit("30 per minute")
def registrar_ingreso(codigo):
    r = pase_por_codigo(codigo)
    if not r:
        return error("Codigo no encontrado.", 404)
    res = evaluar(r)
    if res["acceso"]:
        c = db()
        c.execute("UPDATE pases SET usos=usos+1 WHERE id=?", (r["id"],))
        c.commit()
        res["usos_restantes"] -= 1
    return jsonify(res)
@app.get("/resumen")
def resumen():
    filas = [salida(r) for r in db().execute("SELECT * FROM pases")]
    por_motivo = {m: 0 for m in MOTIVOS}
    for f in filas:
        por_motivo[f["motivo"]] += 1
    return jsonify({"total": len(filas),
                    "vigentes": sum(f["vigente"] for f in filas),
                    "por_motivo": por_motivo})
# ---------- Errores en JSON, sin detalles internos ----------
@app.errorhandler(400)
def e400(_): return error("Solicitud invalida.", 400)
@app.errorhandler(404)
def e404(_): return error("Ruta no encontrada.", 404)
@app.errorhandler(405)
def e405(_): return error("Metodo no permitido en esta ruta.", 405)
@app.errorhandler(413)
def e413(_): return error("El cuerpo de la peticion es demasiado grande.", 413)
@app.errorhandler(429)
def e429(_): return error("Demasiadas peticiones. Espera un momento.", 429)
@app.errorhandler(500)
def e500(_): return error("Error interno del servidor.", 500)
if __name__ == "__main__":
    app.run(debug=False)