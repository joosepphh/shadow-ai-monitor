import requests, json

OLLAMA_URL = "http://localhost:11434/api/generate"
MODELO = "llama3.1:8b"          # debe coincidir con `ollama list`

def preguntar(prompt, como_json=True):
    payload = {"model": MODELO, "prompt": prompt, "stream": False,
               "keep_alive": "30m",                       # deja el modelo cargado en memoria
               "options": {"temperature": 0, "num_predict": 200 if como_json else 400}}
    if como_json:
        payload["format"] = "json"                        # fuerza respuesta en JSON
    r = requests.post(OLLAMA_URL, json=payload, timeout=300)
    r.raise_for_status()
    texto = r.json()["response"]
    return json.loads(texto) if como_json else texto

def calentar():
    """Carga el modelo en memoria antes de empezar (la primera llamada es la más lenta)."""
    try:
        requests.post(OLLAMA_URL, json={"model": MODELO, "prompt": "ok", "stream": False,
                      "keep_alive": "30m", "options": {"num_predict": 1}}, timeout=300)
        return True
    except Exception as e:
        print("No pude calentar el modelo:", e)
        return False

RESPALDO = {"es_ia": False, "categoria": "no_ia", "riesgo": "bajo"}

def clasificar_dominio(dominio, titulo):
    prompt = f"""Eres un analista de seguridad. Dado un sitio web, indica si es una
herramienta de inteligencia artificial.
Dominio: {dominio}
Título: {titulo}
Responde SOLO con JSON con estas claves:
{{"es_ia": true/false, "categoria": "chatbot|codigo|imagenes|audio|otra|no_ia", "riesgo": "alto|medio|bajo"}}"""
    try:
        r = preguntar(prompt)
        if not isinstance(r, dict):
            return dict(RESPALDO)
        # el modelo a veces devuelve "true" como texto
        r["es_ia"] = str(r.get("es_ia", False)).strip().lower() == "true"
        r.setdefault("categoria", "otra")
        r.setdefault("riesgo", "medio")
        return r
    except Exception as e:
        print("Ollama falló con", dominio, "->", e)
        return dict(RESPALDO)             # respaldo si el modelo falla