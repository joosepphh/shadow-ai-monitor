import json, sqlite3, time, shutil, yaml
from pathlib import Path
from urllib.parse import urlparse
from ia import clasificar_dominio

BASE = Path(__file__).resolve().parent.parent
CARPETA = BASE / "compartida"
PROCESADOS = CARPETA / "procesados"
PROCESADOS.mkdir(exist_ok=True)
DB = BASE / "shadowai.db"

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

def procesar_registro(reg, catalogo, con):
    dominio = (urlparse(reg["url"]).hostname or "").removeprefix("www.")
    if not dominio:
        return
    h = buscar_en_catalogo(dominio, catalogo)
    if h:
        herramienta, categoria, riesgo, origen = h["nombre"], h["categoria"], h["riesgo"], "catalogo"
    else:
        c = clasificar_dominio(dominio, reg.get("titulo", ""))
        if not c.get("es_ia"):
            return                      # no es IA: se descarta
        herramienta, categoria, origen = dominio, c["categoria"], "ia_local"
        riesgo = "no_autorizada"        # lo desconocido se trata como no autorizado

    con.execute("INSERT INTO registros(usuario,dominio,titulo,hora,herramienta,categoria,riesgo,origen) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (reg["usuario"], dominio, reg.get("titulo"), reg["hora"], herramienta, categoria, riesgo, origen))
    if riesgo == "no_autorizada":
        con.execute("INSERT INTO alertas(hora,usuario,tipo,detalle) VALUES(?,?,?,?)",
                    (reg["hora"], reg["usuario"], "herramienta_no_autorizada",
                     f"Uso de {herramienta} ({dominio})"))
    con.commit()

def main():
    iniciar_db()
    catalogo = cargar_catalogo()
    print("Motor activo, vigilando", CARPETA)
    while True:
        for archivo in CARPETA.glob("*.jsonl"):
            con = sqlite3.connect(DB)
            for linea in archivo.read_text(encoding="utf-8").splitlines():
                if linea.strip():
                    procesar_registro(json.loads(linea), catalogo, con)
            con.close()
            shutil.move(str(archivo), PROCESADOS / archivo.name)
            print("Procesado:", archivo.name)
        time.sleep(3)

if __name__ == "__main__":
    main()
