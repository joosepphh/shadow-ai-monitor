import sqlite3, shutil, tempfile, json, time, hashlib, getpass, glob, os
from pathlib import Path
from datetime import datetime, timezone

SALIDA = Path(r"\\vmware-host\Shared Folders\compartida")
USUARIO = "usuario-" + hashlib.sha256(getpass.getuser().encode()).hexdigest()[:6]  # anónimo
INTERVALO = 5

def rutas_historial():
    r = []
    r += [("firefox", p) for p in glob.glob(os.path.expandvars(
        r"%APPDATA%\Mozilla\Firefox\Profiles\*\places.sqlite"))]
    r += [("chrome", os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data\Default\History"))]
    return [(n, p) for n, p in r if os.path.exists(p)]

def leer(nav, ruta, desde_unix):
    tmp = tempfile.mkdtemp()
    copia = os.path.join(tmp, "h.sqlite")
    shutil.copy2(ruta, copia)                       # el original está bloqueado por el navegador
    if os.path.exists(ruta + "-wal"):
        shutil.copy2(ruta + "-wal", copia + "-wal")
    con = sqlite3.connect(copia)
    if nav == "firefox":
        q = ("SELECT p.url, p.title, v.visit_date/1000000.0 FROM moz_historyvisits v "
             "JOIN moz_places p ON p.id=v.place_id WHERE v.visit_date/1000000.0 > ?")
        filas = con.execute(q, (desde_unix,)).fetchall()
    else:  # chrome: microsegundos desde 1601
        q = ("SELECT u.url, u.title, v.visit_time/1000000.0 - 11644473600 FROM visits v "
             "JOIN urls u ON u.id=v.url WHERE v.visit_time/1000000.0 - 11644473600 > ?")
        filas = con.execute(q, (desde_unix,)).fetchall()
    con.close(); shutil.rmtree(tmp, ignore_errors=True)
    return filas

def main():
    ultimo = time.time()      # solo visitas nuevas desde que arranca
    while True:
        nuevos = []
        for nav, ruta in rutas_historial():
            try:
                for url, titulo, ts in leer(nav, ruta, ultimo):
                    nuevos.append({"usuario": USUARIO, "url": url, "titulo": titulo or "",
                                   "hora": datetime.fromtimestamp(ts, timezone.utc).isoformat()})
                    ultimo = max(ultimo, ts)
            except Exception as e:
                print("Error leyendo", nav, e)
        if nuevos:
            archivo = SALIDA / f"{USUARIO}_{int(time.time())}.jsonl"
            archivo.write_text("\n".join(json.dumps(n) for n in nuevos), encoding="utf-8")
            print("Enviados", len(nuevos))
        time.sleep(INTERVALO)

if __name__ == "__main__":
    main()
