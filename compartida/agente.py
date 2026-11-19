import sqlite3, shutil, tempfile, json, time, hashlib, getpass, glob, os
from pathlib import Path
from datetime import datetime, timezone

SALIDA = Path(r"\\vmware-host\Shared Folders\compartida")
USUARIO = "usuario-" + hashlib.sha256(getpass.getuser().encode()).hexdigest()[:6]  # anónimo
INTERVALO = 5

def rutas_historial():
    r = []
    # Firefox (todos los perfiles)
    r += [("firefox", p) for p in glob.glob(os.path.expandvars(
        r"%APPDATA%\Mozilla\Firefox\Profiles\*\places.sqlite"))]
    # Chrome y Edge (perfil Default y "Profile 1", "Profile 2"...). Edge usa el mismo formato que Chrome.
    for base in (r"%LOCALAPPDATA%\Google\Chrome\User Data", r"%LOCALAPPDATA%\Microsoft\Edge\User Data"):
        base = os.path.expandvars(base)
        r += [("chrome", p) for p in glob.glob(os.path.join(base, "Default", "History"))]
        r += [("chrome", p) for p in glob.glob(os.path.join(base, "Profile *", "History"))]
    return [(n, p) for n, p in r if os.path.exists(p)]

def leer(nav, ruta, desde_unix):
    tmp = tempfile.mkdtemp()
    try:
        copia = os.path.join(tmp, "h.sqlite")
        shutil.copy2(ruta, copia)                   # el original está bloqueado por el navegador
        for ext in ("-wal", "-journal"):
            if os.path.exists(ruta + ext):
                shutil.copy2(ruta + ext, copia + ext)
        con = sqlite3.connect(copia)
        try:
            if nav == "firefox":
                q = ("SELECT p.url, p.title, v.visit_date/1000000.0 FROM moz_historyvisits v "
                     "JOIN moz_places p ON p.id=v.place_id WHERE v.visit_date/1000000.0 > ?")
            else:  # chrome / edge: microsegundos desde 1601
                q = ("SELECT u.url, u.title, v.visit_time/1000000.0 - 11644473600 FROM visits v "
                     "JOIN urls u ON u.id=v.url WHERE v.visit_time/1000000.0 - 11644473600 > ?")
            return con.execute(q, (desde_unix,)).fetchall()
        finally:
            con.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def escribir(nuevos):
    """Escribe primero un .tmp y lo renombra, para que el motor no lea un archivo a medias."""
    base = f"{USUARIO}_{int(time.time() * 1000)}"
    tmp = SALIDA / (base + ".tmp")
    tmp.write_text("\n".join(json.dumps(n, ensure_ascii=False) for n in nuevos), encoding="utf-8")
    tmp.replace(SALIDA / (base + ".jsonl"))

def main():
    if not SALIDA.exists():
        print("No encuentro la carpeta compartida:", SALIDA)
        print("Revisa VMware > Settings > Options > Shared Folders y que VMware Tools esté instalado.")
        return
    print("Agente activo. Usuario:", USUARIO, "| Navegadores:", [n + ":" + os.path.basename(os.path.dirname(p)) for n, p in rutas_historial()])
    ultimo = time.time()      # solo visitas nuevas desde que arranca
    while True:
        desde, nuevos = ultimo, []        # 'desde' es fijo en toda la vuelta, así no se pierden visitas entre navegadores
        for nav, ruta in rutas_historial():
            try:
                for url, titulo, ts in leer(nav, ruta, desde):
                    nuevos.append({"usuario": USUARIO, "url": url, "titulo": titulo or "",
                                   "hora": datetime.fromtimestamp(ts, timezone.utc).isoformat()})
                    ultimo = max(ultimo, ts)
            except Exception as e:
                print("Error leyendo", nav, ruta, "->", e)
        if nuevos:
            try:
                escribir(nuevos)
                print("Enviados", len(nuevos))
            except Exception as e:
                print("No pude escribir en la carpeta compartida:", e)
                ultimo = desde            # reintenta estas visitas en la próxima vuelta
        time.sleep(INTERVALO)

if __name__ == "__main__":
    main()