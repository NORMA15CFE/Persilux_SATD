import base64
import io
import json
import math
import os
import uuid
from datetime import datetime
from functools import wraps

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from flask import Flask, flash, redirect, render_template_string, request, send_file, session, url_for
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "persilux_data.json")
REPORTS_DIR = os.path.join(BASE_DIR, "reportes_pdf")
os.makedirs(REPORTS_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = "persilux-sadt-xalapa-demo-2026"


# ==============================================================================
# 1. DATOS INICIALES Y PERSISTENCIA (SOPORTA FIRESTORE O RESPALDO JSON LOCAL)
# ==============================================================================
def default_data():
    return {
        "usuarios": [
            {
                "id": "usr-01",
                "nombre": "Gerente",
                "username": "gerente",
                "password_hash": generate_password_hash("Gerente123*"),
                "rol": "Gerente",
                "activo": True,
                "correo": "gerencia@persilux-xalapa.mx",
            },
            {
                "id": "usr-02",
                "nombre": "Asesor Comercial Persilux",
                "username": "empleado",
                "password_hash": generate_password_hash("Empleado123*"),
                "rol": "Empleado",
                "activo": True,
                "correo": "ventas@persilux-xalapa.mx",
            },
        ],
        "modelos": [
            {"id": "mod-01", "codigo": "PER-ROL-BO", "nombre": "Enrollable Blackout Premium", "categoria": "Persianas", "material": "Poliéster PVC 100% opaco", "precio_m2": 680.0, "tiempo_base": 5, "margen_pct": 38.0, "activo": True},
            {"id": "mod-02", "codigo": "PER-SHD-05", "nombre": "Sheer Elegance Dual 5%", "categoria": "Persianas", "material": "Tejido traslúcido y franjas blackout", "precio_m2": 790.0, "tiempo_base": 7, "margen_pct": 41.5, "activo": True},
            {"id": "mod-03", "codigo": "PER-ALU-50", "nombre": "Horizontal Aluminio 50mm", "categoria": "Persianas", "material": "Aluminio esmaltado horneado", "precio_m2": 520.0, "tiempo_base": 4, "margen_pct": 34.0, "activo": True},
            {"id": "mod-04", "codigo": "COR-LIN-NT", "nombre": "Cortina Ondulada Lino Natural", "categoria": "Cortinas", "material": "Mezcla lino y poliéster", "precio_m2": 610.0, "tiempo_base": 6, "margen_pct": 36.5, "activo": True},
            {"id": "mod-05", "codigo": "PIS-SPC-05", "nombre": "Piso Vinílico SPC Clic 5mm", "categoria": "Pisos", "material": "Núcleo piedra-polímero 0.5mm", "precio_m2": 540.0, "tiempo_base": 5, "margen_pct": 35.0, "activo": True},
            {"id": "mod-06", "codigo": "LAM-WPC-EXT", "nombre": "Lambrín Decorativo WPC", "categoria": "Lambrín", "material": "Madera plástica compuesta", "precio_m2": 640.0, "tiempo_base": 6, "margen_pct": 37.0, "activo": True},
            {"id": "mod-07", "codigo": "TAP-VIN-3D", "nombre": "Papel Tapiz Vinílico Texturizado", "categoria": "Papel Tapiz", "material": "Vinil lavable soporte no tejido", "precio_m2": 420.0, "tiempo_base": 3, "margen_pct": 39.0, "activo": True},
        ],
        "criterios": [
            {"id": "cri-01", "nombre": "Precio Competitivo (m²)", "peso_pct": 25.0},
            {"id": "cri-02", "nombre": "Durabilidad y Resistencia", "peso_pct": 30.0},
            {"id": "cri-03", "nombre": "Tiempo Entrega (Make-to-Order)", "peso_pct": 25.0},
            {"id": "cri-04", "nombre": "Acabado Estético", "peso_pct": 20.0},
        ],
        "calificaciones": {
            "mod-01": {"cri-01": 8.2, "cri-02": 9.0, "cri-03": 8.5, "cri-04": 9.2},
            "mod-02": {"cri-01": 7.4, "cri-02": 8.6, "cri-03": 7.2, "cri-04": 9.6},
            "mod-03": {"cri-01": 9.3, "cri-02": 8.8, "cri-03": 9.1, "cri-04": 7.8},
            "mod-04": {"cri-01": 8.0, "cri-02": 8.2, "cri-03": 7.8, "cri-04": 9.1},
            "mod-05": {"cri-01": 8.9, "cri-02": 9.4, "cri-03": 8.4, "cri-04": 8.7},
            "mod-06": {"cri-01": 8.1, "cri-02": 9.1, "cri-03": 7.9, "cri-04": 9.0},
            "mod-07": {"cri-01": 9.5, "cri-02": 7.9, "cri-03": 9.4, "cri-04": 8.3},
        },
        "historico": [
            {"id": "op-01", "fecha": "2026-06-12", "modelo_id": "mod-01", "modelo_nombre": "Enrollable Blackout Premium", "m2": 14.5, "venta": 9860.0, "costo": 6113.2, "flujo": 3746.8, "dias": 5, "usuario": "empleado"},
            {"id": "op-02", "fecha": "2026-06-24", "modelo_id": "mod-02", "modelo_nombre": "Sheer Elegance Dual 5%", "m2": 18.0, "venta": 14220.0, "costo": 8318.7, "flujo": 5901.3, "dias": 7, "usuario": "empleado"},
            {"id": "op-03", "fecha": "2026-07-08", "modelo_id": "mod-03", "modelo_nombre": "Horizontal Aluminio 50mm", "m2": 22.0, "venta": 11440.0, "costo": 7550.4, "flujo": 3889.6, "dias": 4, "usuario": "empleado"},
            {"id": "op-04", "fecha": "2026-07-19", "modelo_id": "mod-05", "modelo_nombre": "Piso Vinílico SPC Clic 5mm", "m2": 35.0, "venta": 18900.0, "costo": 12285.0, "flujo": 6615.0, "dias": 6, "usuario": "gerente"},
            {"id": "op-05", "fecha": "2026-08-05", "modelo_id": "mod-01", "modelo_nombre": "Enrollable Blackout Premium", "m2": 20.0, "venta": 13600.0, "costo": 8432.0, "flujo": 5168.0, "dias": 5, "usuario": "empleado"},
            {"id": "op-06", "fecha": "2026-08-18", "modelo_id": "mod-06", "modelo_nombre": "Lambrín Decorativo WPC", "m2": 16.0, "venta": 10240.0, "costo": 6451.2, "flujo": 3788.8, "dias": 6, "usuario": "empleado"},
            {"id": "op-07", "fecha": "2026-09-03", "modelo_id": "mod-02", "modelo_nombre": "Sheer Elegance Dual 5%", "m2": 24.0, "venta": 18960.0, "costo": 11091.6, "flujo": 7868.4, "dias": 8, "usuario": "gerente"},
            {"id": "op-08", "fecha": "2026-09-17", "modelo_id": "mod-04", "modelo_nombre": "Cortina Ondulada Lino Natural", "m2": 15.5, "venta": 9455.0, "costo": 6003.9, "flujo": 3451.1, "dias": 6, "usuario": "empleado"},
            {"id": "op-09", "fecha": "2026-10-04", "modelo_id": "mod-05", "modelo_nombre": "Piso Vinílico SPC Clic 5mm", "m2": 42.0, "venta": 22680.0, "costo": 14742.0, "flujo": 7938.0, "dias": 5, "usuario": "empleado"},
            {"id": "op-10", "fecha": "2026-10-19", "modelo_id": "mod-01", "modelo_nombre": "Enrollable Blackout Premium", "m2": 26.0, "venta": 17680.0, "costo": 10961.6, "flujo": 6718.4, "dias": 6, "usuario": "gerente"},
            {"id": "op-11", "fecha": "2026-11-04", "modelo_id": "mod-07", "modelo_nombre": "Papel Tapiz Vinílico Texturizado", "m2": 28.0, "venta": 11760.0, "costo": 7173.6, "flujo": 4586.4, "dias": 3, "usuario": "empleado"},
            {"id": "op-12", "fecha": "2026-11-16", "modelo_id": "mod-02", "modelo_nombre": "Sheer Elegance Dual 5%", "m2": 21.0, "venta": 16590.0, "costo": 9705.15, "flujo": 6884.85, "dias": 7, "usuario": "empleado"},
        ],
        "mc_params": {
            "iteraciones": 2000,
            "meta_venta": 45000.0,
            "flujo_obj": 15000.0,
            "variabilidad_m2": 0.20,
            "dias_min": 3,
            "dias_max": 9,
        },
    }


def load_db():
    if not os.path.exists(DB_FILE):
        d = default_data()
        save_db(d)
        return d
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_logo_b64():
    for name in ["logo.png", "logo.jpg", "logo.jpeg", "persilux_logo.jpg", "persilux_logo.png"]:
        p = os.path.join(BASE_DIR, name)
        if os.path.exists(p):
            ext = "png" if name.endswith(".png") else "jpeg"
            with open(p, "rb") as f:
                return f"data:image/{ext};base64,{base64.b64encode(f.read()).decode('utf-8')}"
    return None


# ==============================================================================
# 2. MODELOS MATEMÁTICOS DSS (MATRIZ, PEARSON, MONTE CARLO Y 6 GRÁFICAS)
# ==============================================================================
def fig_to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=125, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def calc_matriz(db):
    modelos = [m for m in db["modelos"] if m.get("activo", True)]
    criterios = db["criterios"]
    cals = db["calificaciones"]
    suma_pesos = sum(max(0.0, float(c["peso_pct"])) for c in criterios)
    pesos_norm = {c["id"]: (max(0.0, float(c["peso_pct"])) / suma_pesos if suma_pesos > 0 else 1.0 / max(1, len(criterios))) for c in criterios}

    filas = []
    for m in modelos:
        total = 0.0
        det = {}
        for c in criterios:
            val = float(cals.get(m["id"], {}).get(c["id"], 8.0))
            aporte = round(val * pesos_norm[c["id"]], 3)
            total += aporte
            det[c["id"]] = {"val": val, "aporte": aporte}
        filas.append({
            "id": m["id"],
            "codigo": m["codigo"],
            "nombre": m["nombre"],
            "categoria": m["categoria"],
            "precio_m2": m["precio_m2"],
            "puntaje": round(total, 3),
            "detalle": det,
        })
    filas.sort(key=lambda x: x["puntaje"], reverse=True)
    for i, f in enumerate(filas, 1):
        f["rank"] = i
    return {"filas": filas, "suma_pesos": round(suma_pesos, 1), "mejor": filas[0] if filas else None}


def calc_pearson(historico, vx, vy):
    labels = {
        "m2": "Metros Cuadrados (m²)",
        "venta": "Monto de Venta ($)",
        "costo": "Costo de Producción ($)",
        "flujo": "Flujo de Caja ($)",
        "dias": "Días de Entrega",
    }
    if vx not in labels:
        vx = "m2"
    if vy not in labels:
        vy = "venta"
    if len(historico) < 2:
        return {"r": 0.0, "r2": 0.0, "n": len(historico), "lx": labels[vx], "ly": labels[vy], "desc": "Datos insuficientes.", "img": None}

    df = pd.DataFrame(historico)
    xs = pd.to_numeric(df[vx], errors="coerce").dropna().to_numpy(dtype=float)
    ys = pd.to_numeric(df[vy], errors="coerce").dropna().to_numpy(dtype=float)
    n = min(len(xs), len(ys))
    xs, ys = xs[:n], ys[:n]
    r = 0.0 if (np.std(xs) == 0 or np.std(ys) == 0) else float(np.corrcoef(xs, ys)[0, 1])
    if math.isnan(r):
        r = 0.0
    r = round(max(-1.0, min(1.0, r)), 4)
    r2 = round(r ** 2, 4)

    fuerza = "muy fuerte" if abs(r) >= 0.8 else ("moderada" if abs(r) >= 0.5 else ("débil" if abs(r) >= 0.3 else "nula"))
    dir_txt = "positiva" if r > 0.05 else ("negativa" if r < -0.05 else "neutra")

    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    ax.scatter(xs, ys, color="#6A1B6A", s=55, alpha=0.85, edgecolors="#0F172A")
    if n >= 2 and np.std(xs) > 0:
        m_s, b_i = np.polyfit(xs, ys, 1)
        xl = np.linspace(xs.min(), xs.max(), 80)
        ax.plot(xl, m_s * xl + b_i, "--", color="#0F766E", lw=2, label=f"r = {r:.4f}")
        ax.legend()
    ax.set_title(f"Correlación: {labels[vx]} vs {labels[vy]}", fontsize=10, fontweight="bold")
    ax.set_xlabel(labels[vx], fontsize=8.5)
    ax.set_ylabel(labels[vy], fontsize=8.5)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    return {
        "r": r,
        "r2": r2,
        "n": n,
        "lx": labels[vx],
        "ly": labels[vy],
        "desc": f"Correlación lineal {fuerza} y {dir_txt} (r = {r:.4f} | R² = {r2:.1%}).",
        "img": fig_to_b64(fig),
    }


def calc_montecarlo(db):
    p = db["mc_params"]
    iters = int(p.get("iteraciones", 2000))
    meta_v = float(p.get("meta_venta", 45000.0))
    flujo_o = float(p.get("flujo_obj", 15000.0))
    var_m2 = float(p.get("variabilidad_m2", 0.20))
    d_min = int(p.get("dias_min", 3))
    d_max = int(p.get("dias_max", 9))

    rng = np.random.default_rng(42)
    hist = db["historico"]
    if hist:
        df = pd.DataFrame(hist)
        m2_mean = max(5.0, float(df["m2"].mean()))
        dias_mean = float(df["dias"].mean())
    else:
        m2_mean, dias_mean = 20.0, (d_min + d_max) / 2.0

    activos = [m for m in db["modelos"] if m.get("activo", True)]
    precio_prom = float(np.mean([m["precio_m2"] for m in activos])) if activos else 600.0
    margen_prom = float(np.mean([m["margen_pct"] / 100.0 for m in activos])) if activos else 0.37

    pedidos = rng.integers(3, 8, size=iters)
    m2_mat = np.clip(rng.normal(m2_mean, m2_mean * var_m2, size=(iters, 7)), 2.0, None)
    mask = np.arange(7)[None, :] < pedidos[:, None]
    ventas = np.sum(m2_mat * mask, axis=1) * precio_prom * np.clip(rng.normal(1.0, 0.06, size=iters), 0.8, 1.25)
    flujos = ventas * margen_prom
    dias = np.clip(rng.normal(np.clip(dias_mean, d_min, d_max), 1.3, size=iters), d_min, d_max)

    prob_v = round(float(np.mean(ventas >= meta_v) * 100), 1)
    prob_f = round(float(np.mean(flujos >= flujo_o) * 100), 1)
    prob_ok = round(float(np.mean((ventas >= meta_v) & (flujos >= flujo_o)) * 100), 1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.3))
    ax1.hist(ventas, bins=30, color="#6A1B6A", alpha=0.82, edgecolor="#FFF")
    ax1.axvline(meta_v, color="#DC2626", linestyle="--", lw=1.8, label=f"Meta ${meta_v:,.0f}")
    ax1.set_title("Simulación Ventas Mensuales ($)", fontsize=9.5, fontweight="bold")
    ax1.legend(fontsize=8)
    ax1.grid(True, linestyle=":", alpha=0.5)

    ax2.hist(dias, bins=range(d_min, d_max + 2), align="left", color="#0F766E", alpha=0.82, edgecolor="#FFF")
    ax2.axvline(np.mean(dias), color="#0F172A", linestyle="--", lw=1.8, label=f"Media {np.mean(dias):.1f} d")
    ax2.set_title("Simulación Días de Entrega", fontsize=9.5, fontweight="bold")
    ax2.legend(fontsize=8)
    ax2.grid(True, linestyle=":", alpha=0.5)
    for ax in (ax1, ax2):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    return {
        "iteraciones": iters,
        "venta_media": round(float(np.mean(ventas)), 2),
        "flujo_medio": round(float(np.mean(flujos)), 2),
        "dias_media": round(float(np.mean(dias)), 1),
        "prob_venta": prob_v,
        "prob_flujo": prob_f,
        "prob_exito": prob_ok,
        "img": fig_to_b64(fig),
    }


def build_dashboard_6_graficas(db, mat, mc):
    hist = db["historico"]
    if not hist:
        return {"ok": False, "kpis": {}, "graficas": []}
    df = pd.DataFrame(hist)
    df["mes"] = pd.to_datetime(df["fecha"]).dt.to_period("M").astype(str)

    kpis = {
        "ventas": round(float(df["venta"].sum()), 2),
        "flujo": round(float(df["flujo"].sum()), 2),
        "m2": round(float(df["m2"].sum()), 1),
        "dias": round(float(df["dias"].mean()), 1),
        "top_modelo": mat["mejor"]["nombre"] if mat.get("mejor") else "N/D",
        "prob_exito": mc["prob_exito"],
    }

    gs = []
    # 1. Ventas por mes
    g1 = df.groupby("mes", as_index=False)["venta"].sum().sort_values("mes")
    f1, a1 = plt.subplots(figsize=(4.6, 2.8))
    a1.plot(g1["mes"], g1["venta"], marker="o", color="#6A1B6A", lw=2.2)
    a1.fill_between(g1["mes"], g1["venta"], color="#6A1B6A", alpha=0.12)
    a1.set_title("1. Ventas Mensuales ($)", fontsize=9, fontweight="bold")
    a1.tick_params(axis="x", labelsize=7.5, rotation=20)
    a1.grid(True, linestyle=":", alpha=0.5)
    a1.spines["top"].set_visible(False); a1.spines["right"].set_visible(False)
    gs.append(fig_to_b64(f1))

    # 2. Ingresos por modelo
    g2 = df.groupby("modelo_nombre", as_index=False)["venta"].sum().sort_values("venta")
    f2, a2 = plt.subplots(figsize=(4.6, 2.8))
    a2.barh([x[:18] for x in g2["modelo_nombre"]], g2["venta"], color="#0F766E")
    a2.set_title("2. Ingresos por Modelo ($)", fontsize=9, fontweight="bold")
    a2.tick_params(axis="y", labelsize=7.5)
    a2.grid(True, axis="x", linestyle=":", alpha=0.5)
    a2.spines["top"].set_visible(False); a2.spines["right"].set_visible(False)
    gs.append(fig_to_b64(f2))

    # 3. Volumen m2 por modelo
    g3 = df.groupby("modelo_nombre", as_index=False)["m2"].sum().sort_values("m2", ascending=False).head(6)
    f3, a3 = plt.subplots(figsize=(4.6, 2.8))
    a3.bar(range(len(g3)), g3["m2"], color="#7E22CE")
    a3.set_xticks(range(len(g3)))
    a3.set_xticklabels([x[:12] for x in g3["modelo_nombre"]], fontsize=7.5, rotation=20)
    a3.set_title("3. Volumen Comercializado (m²)", fontsize=9, fontweight="bold")
    a3.grid(True, axis="y", linestyle=":", alpha=0.5)
    a3.spines["top"].set_visible(False); a3.spines["right"].set_visible(False)
    gs.append(fig_to_b64(f3))

    # 4. Ranking Matriz de Ponderación
    filas = mat["filas"][:6]
    f4, a4 = plt.subplots(figsize=(4.6, 2.8))
    if filas:
        a4.barh([x["nombre"][:18] for x in filas][::-1], [x["puntaje"] for x in filas][::-1], color="#4338CA")
        a4.set_xlim(0, 10)
    a4.set_title("4. Ranking Matriz de Ponderación", fontsize=9, fontweight="bold")
    a4.tick_params(axis="y", labelsize=7.5)
    a4.grid(True, axis="x", linestyle=":", alpha=0.5)
    a4.spines["top"].set_visible(False); a4.spines["right"].set_visible(False)
    gs.append(fig_to_b64(f4))

    # 5. Flujo de Caja Mensual
    g5 = df.groupby("mes", as_index=False)["flujo"].sum().sort_values("mes")
    f5, a5 = plt.subplots(figsize=(4.6, 2.8))
    a5.bar(g5["mes"], g5["flujo"], color="#0284C7")
    a5.set_title("5. Flujo de Caja Mensual ($)", fontsize=9, fontweight="bold")
    a5.tick_params(axis="x", labelsize=7.5, rotation=20)
    a5.grid(True, axis="y", linestyle=":", alpha=0.5)
    a5.spines["top"].set_visible(False); a5.spines["right"].set_visible(False)
    gs.append(fig_to_b64(f5))

    # 6. Probabilidades Monte Carlo
    f6, a6 = plt.subplots(figsize=(4.6, 2.8))
    a6.bar(["Meta Venta", "Flujo Obj.", "Éxito Conj."], [mc["prob_venta"], mc["prob_flujo"], mc["prob_exito"]], color=["#6A1B6A", "#0F766E", "#16A34A"])
    a6.set_ylim(0, 105)
    a6.set_title("6. Probabilidades Monte Carlo (%)", fontsize=9, fontweight="bold")
    a6.grid(True, axis="y", linestyle=":", alpha=0.5)
    a6.spines["top"].set_visible(False); a6.spines["right"].set_visible(False)
    gs.append(fig_to_b64(f6))

    return {"ok": True, "kpis": kpis, "graficas": gs}


# ==============================================================================
# 3. GENERACIÓN DE LOS 2 REPORTES PDF OFICIALES
# ==============================================================================
def crear_pdf_reporte(tipo, db, mat, mc, user):
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("T", parent=styles["Heading1"], textColor=colors.HexColor("#6A1B6A"), fontSize=15)
    sub_s = ParagraphStyle("S", parent=styles["Normal"], textColor=colors.HexColor("#334155"), fontSize=9.5, spaceAfter=10)
    story = []

    if tipo == "1":
        path = os.path.join(REPORTS_DIR, "Reporte_01_Matriz_Catalogo_Persilux.pdf")
        doc = SimpleDocTemplate(path, pagesize=letter, topMargin=45, bottomMargin=40)
        story.append(Paragraph("PERSILUX XALAPA — Reporte 1: Matriz de Ponderación y Catálogo (m²)", title_s))
        story.append(Paragraph(f"Generado por: {user['nombre']} ({user['rol']}) | {datetime.now().strftime('%Y-%m-%d %H:%M')}", sub_s))
        data = [["#", "Código", "Modelo", "Categoría", "Precio/m²", "Puntaje"]]
        for f in mat["filas"]:
            data.append([str(f["rank"]), f["codigo"], f["nombre"], f["categoria"], f"${f['precio_m2']:,.2f}", f"{f['puntaje']:.3f}"])
        t = Table(data, colWidths=[0.4 * inch, 1.1 * inch, 2.4 * inch, 1.1 * inch, 1.0 * inch, 0.9 * inch])
    else:
        path = os.path.join(REPORTS_DIR, "Reporte_02_Historico_MonteCarlo_Persilux.pdf")
        doc = SimpleDocTemplate(path, pagesize=letter, topMargin=45, bottomMargin=40)
        story.append(Paragraph("PERSILUX XALAPA — Reporte 2: Histórico Operativo y Monte Carlo", title_s))
        story.append(Paragraph(f"Iteraciones: {mc['iteraciones']:,} | Venta Media: ${mc['venta_media']:,.2f} | Éxito Conjunto: {mc['prob_exito']}%", sub_s))
        data = [["Fecha", "Modelo", "m²", "Venta ($)", "Flujo ($)", "Entrega"]]
        for op in db["historico"][:20]:
            data.append([op["fecha"], op["modelo_nombre"][:26], f"{op['m2']:.1f}", f"${op['venta']:,.2f}", f"${op['flujo']:,.2f}", f"{op['dias']} d"])
        t = Table(data, colWidths=[1.0 * inch, 2.3 * inch, 0.7 * inch, 1.1 * inch, 1.1 * inch, 0.7 * inch])

    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6A1B6A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))
    doc.build(story)
    return path


# ==============================================================================
# 4. PLANTILLA ÚNICA HTML/BOOTSTRAP (ESTILO COBRONUBE + IDENTIDAD PERSILUX)
# ==============================================================================
BASE_HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SADT Persilux — Sistema de Apoyo a la Toma de Decisiones</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <style>
    :root { --p-purple: #6A1B6A; --p-dark: #4A124A; --sidebar: #0F172A; --bg: #F8FAFC; }
    body { background: var(--bg); font-family: 'Segoe UI', system-ui, sans-serif; color: #1E293B; }
    .sidebar { width: 245px; min-height: 100vh; background: var(--sidebar); color: #E2E8F0; position: fixed; top: 0; left: 0; display: flex; flex-direction: column; }
    .brand { background: #FFF; padding: 14px; border-bottom: 3px solid var(--p-purple); display: flex; align-items: center; gap: 10px; }
    .sidebar .nav-link { color: #CBD5E1; margin: 2px 10px; border-radius: 8px; padding: 9px 14px; font-size: .9rem; }
    .sidebar .nav-link:hover, .sidebar .nav-link.active { background: var(--p-purple); color: #FFF; }
    .main { margin-left: 245px; min-height: 100vh; }
    .topbar { background: #FFF; border-bottom: 1px solid #E2E8F0; padding: 11px 22px; display: flex; justify-content: space-between; align-items: center; }
    .btn-persilux { background: var(--p-purple); color: #FFF; border: none; }
    .btn-persilux:hover { background: var(--p-dark); color: #FFF; }
    .kpi { background: #FFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 15px; box-shadow: 0 2px 6px rgba(15,23,42,.04); }
    .kpi small { font-size: .72rem; font-weight: 700; text-transform: uppercase; color: #64748B; }
    .kpi h4 { margin: 4px 0 0; font-weight: 700; }
    @media (max-width: 900px) { .sidebar { position: relative; width: 100%; min-height: auto; } .main { margin-left: 0; } }
  </style>
</head>
<body>
{% if user %}
<aside class="sidebar">
  <div class="brand">
    {% if logo %}<img src="{{ logo }}" style="height:36px;">{% endif %}
    <div><div class="fw-bold" style="color:var(--p-purple);line-height:1.1;">PERSILUX SADT</div><small class="text-muted" style="font-size:.7rem;">Xalapa • Make-to-Order</small></div>
  </div>
  <nav class="nav flex-column mt-2">
    <a class="nav-link {% if sec=='dashboard' %}active{% endif %}" href="{{ url_for('panel', sec='dashboard') }}">Dashboard (6 Gráficas)</a>
    <a class="nav-link {% if sec=='catalogo' %}active{% endif %}" href="{{ url_for('panel', sec='catalogo') }}">Catálogo Modelos (m²)</a>
    <a class="nav-link {% if sec=='matriz' %}active{% endif %}" href="{{ url_for('panel', sec='matriz') }}">Matriz de Ponderación</a>
    <a class="nav-link {% if sec=='pearson' %}active{% endif %}" href="{{ url_for('panel', sec='pearson') }}">Correlación Pearson</a>
    <a class="nav-link {% if sec=='montecarlo' %}active{% endif %}" href="{{ url_for('panel', sec='montecarlo') }}">Simulación Monte Carlo</a>
    <a class="nav-link {% if sec=='historico' %}active{% endif %}" href="{{ url_for('panel', sec='historico') }}">Histórico Operaciones</a>
    <a class="nav-link {% if sec=='reportes' %}active{% endif %}" href="{{ url_for('panel', sec='reportes') }}">Reportes PDF (2)</a>
    {% if user.rol == 'Gerente' %}
    <a class="nav-link {% if sec=='usuarios' %}active{% endif %}" href="{{ url_for('panel', sec='usuarios') }}">Usuarios y Perfiles</a>
    {% endif %}
  </nav>
  <div class="mt-auto p-3 border-top border-secondary border-opacity-25">
    <div class="small fw-semibold">{{ user.nombre }}</div>
    <span class="badge {% if user.rol=='Gerente' %}bg-warning text-dark{% else %}bg-info text-dark{% endif %} mb-2">{{ user.rol }}</span>
    <a href="{{ url_for('logout') }}" class="btn btn-sm btn-outline-light w-100">Cerrar sesión</a>
  </div>
</aside>
{% endif %}

<div class="main" {% if not user %}style="margin-left:0"{% endif %}>
  {% if user %}
  <div class="topbar">
    <div><span class="badge bg-success">Repositorio Activo (Sync Firestore / Local JSON)</span></div>
    <div class="small text-muted">Universidad Veracruzana • LSCA • SADT Persilux</div>
  </div>
  {% endif %}

  <div class="container-fluid p-4">
    {% with msgs = get_flashed_messages(with_categories=true) %}
      {% for cat, m in msgs %}
        <div class="alert alert-{{ cat }} alert-dismissible fade show">{{ m }}<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>
      {% endfor %}
    {% endwith %}

    {% if not user %}
    <div class="row justify-content-center align-items-center" style="min-height:82vh;">
      <div class="col-md-5 col-lg-4">
        <div class="card border-0 shadow-sm rounded-4 p-4">
          <div class="text-center mb-3">
            {% if logo %}<img src="{{ logo }}" style="max-height:70px;" class="mb-2">{% endif %}
            <h4 class="fw-bold" style="color:var(--p-purple);">SADT Persilux</h4>
            <p class="text-muted small">Sistema de Apoyo a la Toma de Decisiones</p>
          </div>
          <form method="POST" action="{{ url_for('login') }}">
            <div class="mb-3"><label class="form-label small fw-semibold">Usuario</label><input name="username" class="form-control" required placeholder="gerente o empleado"></div>
            <div class="mb-3"><label class="form-label small fw-semibold">Contraseña</label><input type="password" name="password" class="form-control" required placeholder="••••••••••"></div>
            <button class="btn btn-persilux w-100 py-2 fw-semibold">Iniciar Sesión</button>
          </form>
          <hr>
          <div class="small text-muted">
            <div><strong>Gerente:</strong> <code>gerente</code> / <code>Gerente123*</code></div>
            <div><strong>Empleado:</strong> <code>empleado</code> / <code>Empleado123*</code></div>
          </div>
        </div>
      </div>
    </div>

    {% elif sec == 'dashboard' %}
      <div class="d-flex justify-content-between align-items-center mb-3">
        <div><h4 class="fw-bold mb-0">Dashboard Ejecutivo (6 Gráficas)</h4><small class="text-muted">Indicadores comerciales, matriz multicriterio y simulación Monte Carlo</small></div>
        <a href="{{ url_for('panel', sec='reportes') }}" class="btn btn-persilux btn-sm">Exportar PDF</a>
      </div>
      {% if dash.ok %}
      <div class="row g-3 mb-4">
        <div class="col-md-2"><div class="kpi"><small>Ventas Totales</small><h4>${{ "{:,.0f}".format(dash.kpis.ventas) }}</h4></div></div>
        <div class="col-md-2"><div class="kpi"><small>Flujo de Caja</small><h4>${{ "{:,.0f}".format(dash.kpis.flujo) }}</h4></div></div>
        <div class="col-md-2"><div class="kpi"><small>Total m²</small><h4>{{ dash.kpis.m2 }} m²</h4></div></div>
        <div class="col-md-2"><div class="kpi"><small>Entrega Prom.</small><h4>{{ dash.kpis.dias }} días</h4></div></div>
        <div class="col-md-2"><div class="kpi"><small>Mejor Modelo</small><h4 style="font-size:.95rem;">{{ dash.kpis.top_modelo }}</h4></div></div>
        <div class="col-md-2"><div class="kpi"><small>Éxito Monte Carlo</small><h4 class="text-success">{{ dash.kpis.prob_exito }}%</h4></div></div>
      </div>
      <div class="row g-3">
        {% for g in dash.graficas %}
        <div class="col-md-6 col-xl-4"><div class="card border-0 shadow-sm p-3 rounded-3"><img src="data:image/png;base64,{{ g }}" class="img-fluid"></div></div>
        {% endfor %}
      </div>
      {% endif %}

    {% elif sec == 'catalogo' %}
      <h4 class="fw-bold mb-3">Catálogo Técnico y Comercial (Precio por m²)</h4>
      {% if user.rol == 'Gerente' %}
      <form method="POST" action="{{ url_for('accion_catalogo') }}" class="card border-0 shadow-sm p-3 mb-4 rounded-3">
        <div class="row g-2">
          <div class="col-md-2"><input name="codigo" class="form-control form-control-sm" placeholder="Código (PER-01)" required></div>
          <div class="col-md-3"><input name="nombre" class="form-control form-control-sm" placeholder="Nombre del modelo" required></div>
          <div class="col-md-2"><select name="categoria" class="form-select form-select-sm"><option>Persianas</option><option>Cortinas</option><option>Pisos</option><option>Lambrín</option><option>Papel Tapiz</option></select></div>
          <div class="col-md-2"><input name="material" class="form-control form-control-sm" placeholder="Material / Especificación" required></div>
          <div class="col-md-1"><input type="number" step="0.01" name="precio_m2" class="form-control form-control-sm" placeholder="$/m²" required></div>
          <div class="col-md-1"><input type="number" name="tiempo_base" class="form-control form-control-sm" value="5" title="Días base"></div>
          <div class="col-md-1"><button class="btn btn-persilux btn-sm w-100">Agregar</button></div>
        </div>
      </form>
      {% endif %}
      <div class="card border-0 shadow-sm rounded-3 overflow-hidden">
        <table class="table table-hover mb-0 align-middle">
          <thead class="table-dark"><tr><th>Código</th><th>Modelo</th><th>Categoría</th><th>Especificación</th><th>Precio / m²</th><th>Fabricación</th>{% if user.rol=='Gerente' %}<th>Acción</th>{% endif %}</tr></thead>
          <tbody>
            {% for m in db.modelos %}
            <tr>
              <td><code>{{ m.codigo }}</code></td><td class="fw-semibold">{{ m.nombre }}</td><td>{{ m.categoria }}</td><td>{{ m.material }}</td>
              <td class="fw-bold text-success">${{ "{:,.2f}".format(m.precio_m2) }}</td><td>{{ m.tiempo_base }} días</td>
              {% if user.rol=='Gerente' %}
              <td><form method="POST" action="{{ url_for('accion_catalogo') }}"><input type="hidden" name="del_id" value="{{ m.id }}"><button class="btn btn-sm btn-outline-danger">Eliminar</button></form></td>
              {% endif %}
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>

    {% elif sec == 'matriz' %}
      <h4 class="fw-bold mb-1">Matriz de Ponderación Multicriterio</h4>
      <p class="text-muted small">Suma actual de pesos: <strong>{{ mat.suma_pesos }}%</strong> — Alternativa recomendada: <strong class="text-success">{{ mat.mejor.nombre if mat.mejor else 'N/D' }}</strong></p>
      <form method="POST" action="{{ url_for('accion_matriz') }}">
        <div class="card border-0 shadow-sm p-3 mb-3 rounded-3">
          <div class="row g-2 align-items-end">
            {% for c in db.criterios %}
            <div class="col-md-3">
              <label class="form-label small fw-bold">{{ c.nombre }} (%)</label>
              <input type="number" step="0.5" name="peso_{{ c.id }}" value="{{ c.peso_pct }}" class="form-control form-control-sm" {% if user.rol!='Gerente' %}readonly{% endif %}>
            </div>
            {% endfor %}
          </div>
        </div>
        <div class="card border-0 shadow-sm rounded-3 overflow-hidden mb-3">
          <table class="table table-bordered mb-0 align-middle">
            <thead class="table-dark"><tr><th>Rank</th><th>Modelo</th>{% for c in db.criterios %}<th>{{ c.nombre }}</th>{% endfor %}<th>Puntaje Ponderado</th></tr></thead>
            <tbody>
              {% for f in mat.filas %}
              <tr class="{% if f.rank==1 %}table-success{% endif %}">
                <td class="fw-bold">#{{ f.rank }}</td><td>{{ f.nombre }}</td>
                {% for c in db.criterios %}
                <td><input type="number" step="0.1" min="0" max="10" name="cal_{{ f.id }}_{{ c.id }}" value="{{ f.detalle[c.id].val }}" class="form-control form-control-sm" style="width:80px;" {% if user.rol!='Gerente' %}readonly{% endif %}></td>
                {% endfor %}
                <td class="fw-bold fs-6">{{ "%.3f"|format(f.puntaje) }} / 10</td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
        {% if user.rol=='Gerente' %}<button class="btn btn-persilux">Guardar Pesos y Recalcular Matriz</button>{% endif %}
      </form>

    {% elif sec == 'pearson' %}
      <h4 class="fw-bold mb-3">Coeficiente de Correlación de Pearson (r)</h4>
      <form method="GET" action="{{ url_for('panel', sec='pearson') }}" class="card border-0 shadow-sm p-3 mb-4 rounded-3">
        <div class="row g-2 align-items-end">
          <div class="col-md-4"><label class="small fw-bold">Variable X</label>
            <select name="vx" class="form-select form-select-sm">
              <option value="m2" {% if vx=='m2' %}selected{% endif %}>Metros Cuadrados (m²)</option>
              <option value="venta" {% if vx=='venta' %}selected{% endif %}>Monto de Venta ($)</option>
              <option value="costo" {% if vx=='costo' %}selected{% endif %}>Costo Producción ($)</option>
              <option value="dias" {% if vx=='dias' %}selected{% endif %}>Días de Entrega</option>
            </select>
          </div>
          <div class="col-md-4"><label class="small fw-bold">Variable Y</label>
            <select name="vy" class="form-select form-select-sm">
              <option value="venta" {% if vy=='venta' %}selected{% endif %}>Monto de Venta ($)</option>
              <option value="flujo" {% if vy=='flujo' %}selected{% endif %}>Flujo de Caja ($)</option>
              <option value="dias" {% if vy=='dias' %}selected{% endif %}>Días de Entrega</option>
              <option value="m2" {% if vy=='m2' %}selected{% endif %}>Metros Cuadrados (m²)</option>
            </select>
          </div>
          <div class="col-md-4"><button class="btn btn-persilux btn-sm w-100">Calcular Correlación</button></div>
        </div>
      </form>
      <div class="row g-3">
        <div class="col-md-5"><div class="kpi h-100"><small>Resultado Estadístico</small><h2 class="fw-bold mt-2" style="color:var(--p-purple);">r = {{ pearson.r }}</h2><p class="mb-1"><strong>R²:</strong> {{ "%.2f"|format(pearson.r2*100) }}% | <strong>n:</strong> {{ pearson.n }} operaciones</p><p class="text-muted small">{{ pearson.desc }}</p></div></div>
        <div class="col-md-7">{% if pearson.img %}<div class="card border-0 shadow-sm p-3"><img src="data:image/png;base64,{{ pearson.img }}" class="img-fluid"></div>{% endif %}</div>
      </div>

    {% elif sec == 'montecarlo' %}
      <h4 class="fw-bold mb-3">Simulación Probabilística Monte Carlo</h4>
      <form method="POST" action="{{ url_for('accion_mc') }}" class="card border-0 shadow-sm p-3 mb-4 rounded-3">
        <div class="row g-2 align-items-end">
          <div class="col-md-2"><label class="small fw-bold">Iteraciones</label><input type="number" name="iteraciones" value="{{ db.mc_params.iteraciones }}" class="form-control form-control-sm" {% if user.rol!='Gerente' %}readonly{% endif %}></div>
          <div class="col-md-2"><label class="small fw-bold">Meta Venta ($)</label><input type="number" name="meta_venta" value="{{ db.mc_params.meta_venta }}" class="form-control form-control-sm" {% if user.rol!='Gerente' %}readonly{% endif %}></div>
          <div class="col-md-2"><label class="small fw-bold">Flujo Obj. ($)</label><input type="number" name="flujo_obj" value="{{ db.mc_params.flujo_obj }}" class="form-control form-control-sm" {% if user.rol!='Gerente' %}readonly{% endif %}></div>
          <div class="col-md-2"><label class="small fw-bold">Días Mín.</label><input type="number" name="dias_min" value="{{ db.mc_params.dias_min }}" class="form-control form-control-sm" {% if user.rol!='Gerente' %}readonly{% endif %}></div>
          <div class="col-md-2"><label class="small fw-bold">Días Máx.</label><input type="number" name="dias_max" value="{{ db.mc_params.dias_max }}" class="form-control form-control-sm" {% if user.rol!='Gerente' %}readonly{% endif %}></div>
          <div class="col-md-2">{% if user.rol=='Gerente' %}<button class="btn btn-persilux btn-sm w-100">Simular</button>{% endif %}</div>
        </div>
      </form>
      <div class="row g-3 mb-3">
        <div class="col-md-3"><div class="kpi"><small>Venta Mensual Media</small><h4>${{ "{:,.2f}".format(mc.venta_media) }}</h4></div></div>
        <div class="col-md-3"><div class="kpi"><small>Flujo Caja Medio</small><h4>${{ "{:,.2f}".format(mc.flujo_medio) }}</h4></div></div>
        <div class="col-md-3"><div class="kpi"><small>Entrega Estimada</small><h4>{{ mc.dias_media }} días</h4></div></div>
        <div class="col-md-3"><div class="kpi"><small>Prob. Éxito Conjunto</small><h4 class="text-success">{{ mc.prob_exito }}%</h4></div></div>
      </div>
      <div class="card border-0 shadow-sm p-3"><img src="data:image/png;base64,{{ mc.img }}" class="img-fluid"></div>

    {% elif sec == 'historico' %}
      <h4 class="fw-bold mb-3">Histórico de Operaciones (Make-to-Order m²)</h4>
      <form method="POST" action="{{ url_for('accion_historico') }}" class="card border-0 shadow-sm p-3 mb-4 rounded-3">
        <div class="row g-2 align-items-end">
          <div class="col-md-3"><label class="small fw-bold">Fecha</label><input type="date" name="fecha" value="2026-11-23" class="form-control form-control-sm" required></div>
          <div class="col-md-4"><label class="small fw-bold">Modelo</label>
            <select name="modelo_id" class="form-select form-select-sm">{% for m in db.modelos %}<option value="{{ m.id }}">{{ m.nombre }} (${{ m.precio_m2 }}/m²)</option>{% endfor %}</select>
          </div>
          <div class="col-md-2"><label class="small fw-bold">Metros² (m²)</label><input type="number" step="0.1" name="m2" class="form-control form-control-sm" placeholder="Ej. 18.5" required></div>
          <div class="col-md-1"><label class="small fw-bold">Días</label><input type="number" name="dias" value="5" class="form-control form-control-sm" required></div>
          <div class="col-md-2"><button class="btn btn-persilux btn-sm w-100">Registrar</button></div>
        </div>
      </form>
      <div class="card border-0 shadow-sm rounded-3 overflow-hidden">
        <table class="table table-hover mb-0">
          <thead class="table-dark"><tr><th>Fecha</th><th>Modelo</th><th>m²</th><th>Venta ($)</th><th>Flujo Caja ($)</th><th>Entrega</th><th>Registró</th></tr></thead>
          <tbody>
            {% for op in db.historico %}
            <tr><td>{{ op.fecha }}</td><td>{{ op.modelo_nombre }}</td><td>{{ op.m2 }} m²</td><td class="fw-bold">${{ "{:,.2f}".format(op.venta) }}</td><td class="text-success">${{ "{:,.2f}".format(op.flujo) }}</td><td>{{ op.dias }} d</td><td><code>{{ op.usuario }}</code></td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>

    {% elif sec == 'reportes' %}
      <h4 class="fw-bold mb-3">Exportación de Reportes Oficiales en PDF</h4>
      <div class="row g-3">
        <div class="col-md-6"><div class="kpi"><h5>Reporte 1: Matriz de Ponderación y Catálogo</h5><p class="small text-muted">Exporta el ranking multicriterio actual y especificaciones técnicas por m².</p><a href="{{ url_for('descargar_pdf', tipo='1') }}" class="btn btn-persilux">Descargar PDF #1</a></div></div>
        <div class="col-md-6"><div class="kpi"><h5>Reporte 2: Histórico y Simulación Monte Carlo</h5><p class="small text-muted">Exporta las proyecciones probabilísticas de ventas, flujo y tiempos de entrega.</p><a href="{{ url_for('descargar_pdf', tipo='2') }}" class="btn btn-persilux">Descargar PDF #2</a></div></div>
      </div>

    {% elif sec == 'usuarios' and user.rol == 'Gerente' %}
      <h4 class="fw-bold mb-3">Administración de Cuentas y Perfiles</h4>
      <form method="POST" action="{{ url_for('accion_usuarios') }}" class="card border-0 shadow-sm p-3 mb-4 rounded-3">
        <div class="row g-2">
          <div class="col-md-3"><input name="nombre" class="form-control form-control-sm" placeholder="Nombre completo" required></div>
          <div class="col-md-2"><input name="username" class="form-control form-control-sm" placeholder="Usuario" required></div>
          <div class="col-md-2"><input type="password" name="password" class="form-control form-control-sm" placeholder="Contraseña" required></div>
          <div class="col-md-2"><select name="rol" class="form-select form-select-sm"><option value="Empleado">Empleado</option><option value="Gerente">Gerente</option></select></div>
          <div class="col-md-3"><button class="btn btn-persilux btn-sm w-100">Crear Cuenta Individual</button></div>
        </div>
      </form>
      <div class="card border-0 shadow-sm rounded-3 overflow-hidden">
        <table class="table mb-0"><thead class="table-dark"><tr><th>Nombre</th><th>Usuario</th><th>Perfil</th><th>Estado</th></tr></thead>
          <tbody>{% for u in db.usuarios %}<tr><td>{{ u.nombre }}</td><td><code>{{ u.username }}</code></td><td>{{ u.rol }}</td><td><span class="badge bg-success">Activo</span></td></tr>{% endfor %}</tbody>
        </table>
      </div>
    {% endif %}
  </div>
</div>
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""


# ==============================================================================
# 5. RUTAS FLASK
# ==============================================================================
def req_login(f):
    @wraps(f)
    def w(*a, **kw):
        if "user" not in session:
            return redirect(url_for("login"))
        return f(*a, **kw)
    return w


@app.route("/")
def root():
    return redirect(url_for("panel", sec="dashboard") if "user" in session else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        db = load_db()
        uname = request.form.get("username", "").strip().lower()
        pw = request.form.get("password", "")
        for u in db["usuarios"]:
            if u["username"].lower() == uname and u.get("activo", True) and check_password_hash(u["password_hash"], pw):
                session["user"] = {"id": u["id"], "nombre": u["nombre"], "username": u["username"], "rol": u["rol"]}
                return redirect(url_for("panel", sec="dashboard"))
        flash("Credenciales inválidas o cuenta inactiva.", "danger")
    return render_template_string(BASE_HTML, user=None, sec="login", logo=get_logo_b64())


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


@app.route("/app/<sec>")
@req_login
def panel(sec):
    db = load_db()
    mat = calc_matriz(db)
    mc = calc_montecarlo(db)
    dash = build_dashboard_6_graficas(db, mat, mc)
    vx = request.args.get("vx", "m2")
    vy = request.args.get("vy", "venta")
    pearson = calc_pearson(db["historico"], vx, vy)
    return render_template_string(BASE_HTML, user=session["user"], sec=sec, db=db, mat=mat, mc=mc, dash=dash, pearson=pearson, vx=vx, vy=vy, logo=get_logo_b64())


@app.route("/act/catalogo", methods=["POST"])
@req_login
def accion_catalogo():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="catalogo"))
    db = load_db()
    del_id = request.form.get("del_id")
    if del_id:
        db["modelos"] = [m for m in db["modelos"] if m["id"] != del_id]
        flash("Modelo eliminado.", "info")
    else:
        nid = f"mod-{uuid.uuid4().hex[:5]}"
        db["modelos"].append({
            "id": nid,
            "codigo": request.form.get("codigo", "").upper(),
            "nombre": request.form.get("nombre", ""),
            "categoria": request.form.get("categoria", "Persianas"),
            "material": request.form.get("material", ""),
            "precio_m2": float(request.form.get("precio_m2", 500)),
            "tiempo_base": int(request.form.get("tiempo_base", 5)),
            "margen_pct": 36.0,
            "activo": True,
        })
        db["calificaciones"][nid] = {c["id"]: 8.0 for c in db["criterios"]}
        flash("Modelo agregado al catálogo.", "success")
    save_db(db)
    return redirect(url_for("panel", sec="catalogo"))


@app.route("/act/matriz", methods=["POST"])
@req_login
def accion_matriz():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="matriz"))
    db = load_db()
    for c in db["criterios"]:
        c["peso_pct"] = float(request.form.get(f"peso_{c['id']}", c["peso_pct"]))
    for m in db["modelos"]:
        db["calificaciones"].setdefault(m["id"], {})
        for c in db["criterios"]:
            db["calificaciones"][m["id"]][c["id"]] = float(request.form.get(f"cal_{m['id']}_{c['id']}", 8.0))
    save_db(db)
    flash("Matriz de ponderación actualizada.", "success")
    return redirect(url_for("panel", sec="matriz"))


@app.route("/act/mc", methods=["POST"])
@req_login
def accion_mc():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="montecarlo"))
    db = load_db()
    db["mc_params"] = {
        "iteraciones": int(request.form.get("iteraciones", 2000)),
        "meta_venta": float(request.form.get("meta_venta", 45000)),
        "flujo_obj": float(request.form.get("flujo_obj", 15000)),
        "variabilidad_m2": 0.20,
        "dias_min": int(request.form.get("dias_min", 3)),
        "dias_max": int(request.form.get("dias_max", 9)),
    }
    save_db(db)
    flash("Simulación Monte Carlo ejecutada con nuevos parámetros.", "success")
    return redirect(url_for("panel", sec="montecarlo"))


@app.route("/act/historico", methods=["POST"])
@req_login
def accion_historico():
    db = load_db()
    mid = request.form.get("modelo_id")
    mod = next((m for m in db["modelos"] if m["id"] == mid), None)
    if mod:
        m2 = float(request.form.get("m2", 10))
        dias = int(request.form.get("dias", 5))
        venta = round(m2 * mod["precio_m2"], 2)
        costo = round(venta * (1 - mod["margen_pct"] / 100.0), 2)
        db["historico"].insert(0, {
            "id": f"op-{uuid.uuid4().hex[:5]}",
            "fecha": request.form.get("fecha", "2026-11-23"),
            "modelo_id": mid,
            "modelo_nombre": mod["nombre"],
            "m2": m2,
            "venta": venta,
            "costo": costo,
            "flujo": round(venta - costo, 2),
            "dias": dias,
            "usuario": session["user"]["username"],
        })
        save_db(db)
        flash("Operación registrada en el histórico.", "success")
    return redirect(url_for("panel", sec="historico"))


@app.route("/act/usuarios", methods=["POST"])
@req_login
def accion_usuarios():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="usuarios"))
    db = load_db()
    db["usuarios"].append({
        "id": f"usr-{uuid.uuid4().hex[:5]}",
        "nombre": request.form.get("nombre", ""),
        "username": request.form.get("username", "").strip().lower(),
        "password_hash": generate_password_hash(request.form.get("password", "123456")),
        "rol": request.form.get("rol", "Empleado"),
        "activo": True,
    })
    save_db(db)
    flash("Usuario creado correctamente.", "success")
    return redirect(url_for("panel", sec="usuarios"))


@app.route("/pdf/<tipo>")
@req_login
def descargar_pdf(tipo):
    db = load_db()
    mat = calc_matriz(db)
    mc = calc_montecarlo(db)
    pdf_path = crear_pdf_reporte(tipo, db, mat, mc, session["user"])
    return send_file(pdf_path, as_attachment=True)


if __name__ == "__main__":
    print("=== SADT PERSILUX INICIADO ===")
    print("Abre en tu navegador: http://127.0.0.1:5000")
    app.run(debug=True, host="127.0.0.1", port=5000)
