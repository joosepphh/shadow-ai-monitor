import json, sqlite3, time, shutil, yaml
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from ia import clasificar_dominio, calentar

BASE = Path(__file__).resolve().parent.parent
CARPETA = BASE / "compartida"
PROCESADOS = CARPETA / "procesados"
ERRORES = CARPETA / "errores"
DB = BASE / "shadowai.db"

# Sitios que casi nunca son IA: no vale la pena gastar al modelo en ellos
IGNORAR = ("google.com", "bing.com", "microsoft.com", "msn.com", "live.com", "windows.com",
           "microsoftonline.com", "youtube.com", "facebook.com", "instagram.com", "wikipedia.org",
           "gstatic.com", "googleapis.com", "office.com")
MINUTOS_ENTRE_ALERTAS = 5       # una alerta por usuario y herramienta cada 5 min

cache = {}            # dominio -> resultado de la IA (para no preguntar dos veces)
ultima_alerta = {}    # (usuario, herramienta) -> datetime

def iniciar_db():
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS registros(
        id INTEGER PRIMARY KEY, usuario TEXT, dominio TEXT, titulo TEXT, hora TEXT,
        herramienta TEXT, categoria TEXT, riesgo TEXT, origen TEXT);
    CREATE TABLE IF NOT EXISTS alertas(
        id INTEGER PRIMARY KEY, hora TEXT, usuario TEXT, tipo TEXT, detalle TEXT);
    """)
    con.commit(); con.close()

def cargar_catalogo():
    datos = yaml.safe_load(open(BASE / "catalogo.yaml", encoding="utf-8"))
    return datos["herramientas"]

def buscar_en_catalogo(dominio, catalogo):
    for h in catalogo:
        if dominio == h["dominio"] or dominio.endswith("." + h["dominio"]):
            return h
    return None

def clasificar(dominio, titulo):
    if dominio not in cache:
        print(f"  Consultando a Ollama sobre {dominio} ...")
        cache[dominio] = clasificar_dominio(dominio, titulo)
    return cache[dominio]

def debe_alertar(usuario, herramienta, hora):
    try:
        t = datetime.fromisoformat(hora)
    except Exception:
        return True
    ant = ultima_alerta.get((usuario, herramienta))
    if ant is not None:
        try:
            if abs((t - ant).total_seconds()) < MINUTOS_ENTRE_ALERTAS * 60:
                return False
        except TypeError:      # fechas con y sin zona horaria
            pass
    ultima_alerta[(usuario, herramienta)] = t
    return True

def procesar_registro(reg, catalogo, con):
    u = urlparse(reg["url"])
    if u.scheme not in ("http", "https"):      # edge://, chrome://, file:// ...
        return
    dominio = (u.hostname or "").removeprefix("www.")
    if not dominio:
        return
    usuario = reg.get("usuario", "desconocido")
    hora = reg.get("hora", datetime.now().isoformat())
    h = buscar_en_catalogo(dominio, catalogo)
    if h:
        herramienta, categoria, riesgo, origen = h["nombre"], h["categoria"], h["riesgo"], "catalogo"
    else:
        if dominio.endswith(IGNORAR):
            return
        c = clasificar(dominio, reg.get("titulo", ""))
        if not c.get("es_ia"):
            return                      # no es IA: se descarta
        herramienta, categoria, origen = dominio, c.get("categoria", "otra"), "ia_local"
        riesgo = "no_autorizada"        # lo desconocido se trata como no autorizado

    con.execute("INSERT INTO registros(usuario,dominio,titulo,hora,herramienta,categoria,riesgo,origen) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (usuario, dominio, reg.get("titulo"), hora, herramienta, categoria, riesgo, origen))
    if riesgo == "no_autorizada" and debe_alertar(usuario, herramienta, hora):
        con.execute("INSERT INTO alertas(hora,usuario,tipo,detalle) VALUES(?,?,?,?)",
                    (hora, usuario, "herramienta_no_autorizada", f"Uso de {herramienta} ({dominio})"))
    con.commit()

def procesar_archivo(archivo, catalogo):
    """Procesa un .jsonl. Si algo falla, el archivo va a errores/ y no se repite."""
    con = sqlite3.connect(DB)
    try:
        for n, linea in enumerate(archivo.read_text(encoding="utf-8").splitlines(), 1):
            if not linea.strip():
                continue
            try:
                procesar_registro(json.loads(linea), catalogo, con)
            except Exception as e:
                print(f"  Línea {n} ignorada: {e}")
        destino = PROCESADOS
    except Exception as e:
        print("Error con", archivo.name, e)
        destino = ERRORES
    finally:
        con.close()
    shutil.move(str(archivo), destino / archivo.name)
    print("Procesado:", archivo.name, "->", destino.name)

def ciclo(catalogo):
    for archivo in sorted(CARPETA.glob("*.jsonl")):
        procesar_archivo(archivo, catalogo)

def main():
    for d in (CARPETA, PROCESADOS, ERRORES):
        d.mkdir(parents=True, exist_ok=True)
    iniciar_db()
    catalogo = cargar_catalogo()
    print("Cargando el modelo en memoria (puede tardar un poco)...")
    calentar()
    print("Motor activo, vigilando", CARPETA)
    while True:
        ciclo(catalogo)
        time.sleep(3)

if __name__ == "__main__":
    main()