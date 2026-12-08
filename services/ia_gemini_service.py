import re
from google import genai
from google.genai import types
from config import GEMINI_API_KEY, GEMINI_MODEL


def _resumen_local_fallback(pregunta: str, contexto_datos: dict, motivo: str) -> str:
    kpis = contexto_datos.get("kpis_historico") or {}
    mejor = contexto_datos.get("mejor_modelo_matriz") or {}
    ranking = contexto_datos.get("ranking_matriz") or []
    modelos = contexto_datos.get("modelos") or []
    mc = contexto_datos.get("montecarlo") or {}
    pearson = contexto_datos.get("correlacion_m2_venta") or {}
    weka = contexto_datos.get("clasificacion_weka") or {}

    total_ops = kpis.get("total_ops", 0)
    ventas = kpis.get("ventas", 0)
    flujo = kpis.get("flujo", 0)
    m2 = kpis.get("m2", 0)
    dias = kpis.get("dias", 0)
    top_nombre = mejor.get("nombre", "Cortina Ondulada Lino Natural")
    top_puntaje = mejor.get("puntaje", 0)

    q = (pregunta or "").lower()

    if any(p in q for p in ("producto", "modelo", "catalogo", "catálogo", "cuantos modelos", "cuántos modelos")):
        total_mod = len(modelos) or len(ranking)
        top3 = ", ".join(f"{r.get('nombre')} ({r.get('puntaje')}/10)" for r in ranking[:3]) or top_nombre
        cuerpo = (
            f"El catálogo cuenta con {total_mod} modelos activos registrados en el sistema.\n"
            f"• Top en la Matriz Multicriterio: {top3}.\n"
            f"• Recomendación comercial: priorizar {top_nombre} en cotizaciones residenciales y de mayor metraje en Xalapa."
        )
    elif any(p in q for p in ("entrega", "dias", "días", "agilizar", "retraso", "tiempo", "tarda")):
        retrasos = weka.get("Riesgo_Retraso", 0)
        cuerpo = (
            f"El tiempo de entrega promedio actual es de {dias} días en las {total_ops} operaciones registradas "
            f"(con {retrasos} operaciones clasificadas en riesgo de retraso).\n"
            f"• Acción recomendada: agilizar la fabricación bajo pedido en modelos de alta rotación y alta calificación como {top_nombre}, "
            f"y estandarizar cortes previos para reducir cuellos de botella en pedidos superiores a 20 m²."
        )
    elif any(p in q for p in ("flujo", "caja", "dinero", "ganancia", "rentabilidad", "margen")):
        margen = (flujo / ventas * 100) if ventas else 0
        cuerpo = (
            f"El flujo de caja acumulado asciende a ${flujo:,.2f} sobre ${ventas:,.2f} en ventas totales "
            f"(margen operativo neto del {margen:.1f}%).\n"
            f"• Acción recomendada: impulsar pedidos de mayor superficie (correlación m² vs. venta r = {pearson.get('r', 0)}) "
            f"y solicitar anticipo del 50–60% en fabricación Make-to-Order."
        )
    elif any(p in q for p in ("operacion", "operación", "operaciones", "registros", "pedidos", "historico", "histórico")):
        cuerpo = (
            f"Actualmente hay {total_ops} operaciones registradas en el histórico, sumando ${ventas:,.2f} en ventas, "
            f"${flujo:,.2f} en flujo de caja y {m2:,.1f} m² comercializados (entrega media de {dias} días)."
        )
    elif any(p in q for p in ("monte carlo", "montecarlo", "riesgo", "probabilidad", "simulacion", "simulación")):
        cuerpo = (
            f"La simulación Monte Carlo proyecta una venta mensual media de ${mc.get('venta_media', 0):,.2f}, "
            f"flujo medio de ${mc.get('flujo_medio', 0):,.2f} y una probabilidad de éxito conjunto del {mc.get('prob_exito', 0)}%."
        )
    else:
        cuerpo = (
            f"Con base en las {total_ops} operaciones de Persilux (${ventas:,.2f} en ventas y ${flujo:,.2f} de flujo de caja): "
            f"{top_nombre} lidera la matriz ({top_puntaje}/10), el tiempo promedio de entrega es de {dias} días "
            f"y la probabilidad de éxito Monte Carlo es del {mc.get('prob_exito', 0)}%."
        )

    return f"[Modo analítico directo — {motivo}]\nConsulta: \"{pregunta}\"\n\n{cuerpo}"


def consultar_asistente_persilux(pregunta: str, contexto_datos: dict) -> dict:
    api_key = (GEMINI_API_KEY or "").strip()
    if not api_key or api_key == "AQUI_VA_TU_API_KEY":
        return {
            "ok": True,
            "respuesta": _resumen_local_fallback(pregunta, contexto_datos, "Sin API Key"),
            "fuente": "Motor analítico local",
        }

    prompt = (
        "Eres el asistente analítico del SATD para Persilux en Xalapa (negocio Make-to-Order "
        "de persianas, cortinas, pisos SPC, lambrín y papel tapiz cotizado por m²). "
        "Responde de forma breve, directa y accionable en español, sin usar asteriscos de Markdown, "
        "basándote en los datos reales del sistema:\n"
        f"{contexto_datos}\n\nPregunta del usuario: {pregunta}"
    )

    modelos_a_probar = []
    for m in [
        GEMINI_MODEL,
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash",
    ]:
        m_clean = (m or "").strip()
        if m_clean and m_clean not in modelos_a_probar:
            modelos_a_probar.append(m_clean)

    ultimo_error = "Sin respuesta"
    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=10000),
        )

        for modelo in modelos_a_probar:
            try:
                resp = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.3),
                )
                texto = (resp.text or "").strip()
                if texto:
                    texto_limpio = re.sub(r"\*\*(.*?)\*\*", r"\1", texto)
                    return {
                        "ok": True,
                        "respuesta": texto_limpio,
                        "fuente": f"Gemini ({modelo})",
                    }
            except Exception as exc:
                err_str = str(exc)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    ultimo_error = f"Cuota temporal alcanzada ({modelo})"
                    break
                if "404" in err_str or "NOT_FOUND" in err_str:
                    ultimo_error = f"Modelo no disponible ({modelo})"
                    continue
                if "504" in err_str or "DEADLINE_EXCEEDED" in err_str:
                    ultimo_error = f"Tiempo de espera agotado ({modelo})"
                    continue
                if "503" in err_str:
                    ultimo_error = "Alta demanda en Gemini (503)"
                    continue
                if "401" in err_str or "403" in err_str or "API_KEY" in err_str.upper():
                    ultimo_error = "API Key inválida o sin permisos"
                    break
                ultimo_error = f"Error Gemini: {err_str[:90]}"
                break
    except Exception as exc:
        ultimo_error = f"Error de conexión: {str(exc)[:90]}"

    return {
        "ok": True,
        "respuesta": _resumen_local_fallback(pregunta, contexto_datos, ultimo_error),
        "fuente": "Motor analítico local",
    }
