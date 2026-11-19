import requests, json

OLLAMA_URL = "http://localhost:11434/api/generate"
MODELO = "llama3.1:8b"

def preguntar(prompt, como_json=True):
    payload = {"model": MODELO, "prompt": prompt, "stream": False,
               "options": {"temperature": 0}}
    if como_json:
        payload["format"] = "json"      # fuerza respuesta en JSON
    r = requests.post(OLLAMA_URL, json=payload, timeout=180)
    r.raise_for_status()
    texto = r.json()["response"]
    return json.loads(texto) if como_json else texto

def clasificar_dominio(dominio, titulo):
    prompt = f"""Eres un analista de seguridad. Dado un sitio web, indica si es una
herramienta de inteligencia artificial.
Dominio: {dominio}
Título: {titulo}
Responde SOLO con JSON con estas claves:
{{"es_ia": true/false, "categoria": "chatbot|codigo|imagenes|audio|otra|no_ia", "riesgo": "alto|medio|bajo"}}"""
    try:
        return preguntar(prompt)
    except Exception:
        return {"es_ia": False, "categoria": "no_ia", "riesgo": "bajo"}  # respaldo si el modelo falla
