import re
from ia import preguntar

REGLAS = {
    "tarjeta": r"\b(?:\d{4}[ -]?){3}\d{4}\b",
    "identidad_hn": r"\b\d{4}-\d{4}-\d{5}\b",
    "correo": r"\b[\w.+-]+@[\w-]+\.[\w.]+\b",
    "clave": r"(?i)(password|contraseña|clave)\s*[:=]\s*\S+",
}

def reglas_rapidas(texto):
    return [n for n, p in REGLAS.items() if re.search(p, texto)]

def analizar_contexto(texto):
    prompt = f"""Analiza si este texto contiene información sensible de una organización
(deudas de clientes, datos personales, contraseñas, documentos internos, información financiera).
Texto: \"\"\"{texto}\"\"\"
Responde SOLO con JSON:
{{"sensible": true/false, "tipo": "texto corto", "explicacion": "una frase en español"}}"""
    try:
        return preguntar(prompt)
    except Exception:
        return {"sensible": False, "tipo": "", "explicacion": "El modelo no respondió"}

def analizar(texto):
    reglas = reglas_rapidas(texto)
    ctx = analizar_contexto(texto)
    return {"reglas": reglas, "contexto": ctx,
            "sensible": bool(reglas) or ctx.get("sensible", False)}

def resumen_admin(total_alertas, herramientas_no_aut, usuarios):
    prompt = f"""Eres un asistente de ciberseguridad interno de una empresa. Esta empresa ya
informó a sus empleados que su uso de herramientas de IA en equipos corporativos es
monitoreado por política de seguridad (shadow AI). Tu tarea es redactar, en español
sencillo y en máximo 5 líneas, un reporte interno de rutina para el administrador de TI,
basado en estos datos ya recolectados:

- Total de alertas: {total_alertas}
- Herramientas de IA no autorizadas detectadas: {herramientas_no_aut}
- Usuarios involucrados (identificadores anónimos, no nombres reales): {usuarios}

Describe qué pasó y qué acción de seguimiento debería tomar el administrador."""
    return preguntar(prompt, como_json=False)
