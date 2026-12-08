import base64
import io
import os
import tempfile
from datetime import datetime
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import REPORTS_DIR


def _b64_a_imagen_rl(b64_str: str | None, width_in: float, max_height_in: float = 2.6) -> RLImage | None:
    if not b64_str:
        return None
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    tmp.write(base64.b64decode(b64_str))
    tmp.flush()
    tmp.close()

    img = RLImage(tmp.name)
    if img.imageWidth > 0 and img.imageHeight > 0:
        w = width_in * inch
        h = w * (img.imageHeight / img.imageWidth)
        if h > max_height_in * inch:
            h = max_height_in * inch
            w = h * (img.imageWidth / img.imageHeight)
        img.drawWidth = w
        img.drawHeight = h
    return img


def _grafica_matriz_b64(mat: dict) -> str | None:
    filas = (mat.get("filas") or [])[:8]
    if not filas:
        return None
    fig, ax = plt.subplots(figsize=(7.0, 2.7))
    ax.barh([f["nombre"][:24] for f in filas][::-1], [float(f["puntaje"]) for f in filas][::-1], color="#6A1B6A")
    ax.set_xlim(0, 10.5)
    ax.set_xlabel("Puntaje Ponderado (0 - 10)", fontsize=8.5)
    ax.set_title("Ranking Multicriterio de Modelos Persilux", fontsize=10, fontweight="bold")
    ax.grid(True, axis="x", linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def _grafica_weka_b64(weka_data: dict) -> str | None:
    conteo = (weka_data or {}).get("conteo") or {}
    if not conteo:
        return None
    cats = ["Alta_Rentabilidad", "Estandar", "Riesgo_Retraso"]
    vals = [int(conteo.get(c, 0)) for c in cats]
    fig, ax = plt.subplots(figsize=(6.8, 2.6))
    ax.bar(cats, vals, color=["#16A34A", "#64748B", "#DC2626"], width=0.5)
    ax.set_ylabel("Operaciones", fontsize=8.5)
    ax.set_title("Distribución Clasificación Weka (J48)", fontsize=10, fontweight="bold")
    ax.grid(True, axis="y", linestyle=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def _estilo_tabla() -> TableStyle:
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6A1B6A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ])


def crear_pdf_reporte(tipo: str, db_data: dict, mat: dict, mc: dict, user: dict, weka_data: dict | None = None) -> str:
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("T", parent=styles["Heading1"], textColor=colors.HexColor("#6A1B6A"), fontSize=14.5)
    sub_s = ParagraphStyle("S", parent=styles["Normal"], textColor=colors.HexColor("#334155"), fontSize=9.2, spaceAfter=10)
    story = []

    if tipo == "1":
        path = os.path.join(REPORTS_DIR, "Reporte_01_Matriz_Catalogo_Persilux.pdf")
        doc = SimpleDocTemplate(path, pagesize=letter, topMargin=40, bottomMargin=36)
        story.append(Paragraph("PERSILUX XALAPA — Reporte 1: Matriz de Ponderación y Catálogo (m²)", title_s))
        story.append(Paragraph(f"Generado por: {user['nombre']} ({user['rol']}) | {datetime.now().strftime('%Y-%m-%d %H:%M')}", sub_s))
        img = _b64_a_imagen_rl(_grafica_matriz_b64(mat), width_in=6.9, max_height_in=2.5)
        if img:
            story.append(img)
            story.append(Spacer(1, 10))
        data = [["#", "Código", "Modelo", "Categoría", "Precio/m²", "Puntaje"]]
        for f in mat.get("filas") or []:
            data.append([str(f["rank"]), f["codigo"], f["nombre"][:28], f["categoria"], f"${float(f['precio_m2']):,.2f}", f"{float(f['puntaje']):.3f}"])
        t = Table(data, colWidths=[0.4 * inch, 1.0 * inch, 2.5 * inch, 1.1 * inch, 1.0 * inch, 0.9 * inch])
        t.setStyle(_estilo_tabla())
        story.append(t)

    elif tipo == "3":
        path = os.path.join(REPORTS_DIR, "Reporte_03_Mineria_Weka_Persilux.pdf")
        doc = SimpleDocTemplate(path, pagesize=letter, topMargin=40, bottomMargin=36)
        w_info = weka_data or {}
        conteo = w_info.get("conteo") or {}
        story.append(Paragraph("PERSILUX XALAPA — Reporte 3: Minería de Datos y Clasificación Weka (J48)", title_s))
        story.append(Paragraph(
            f"Alta Rentabilidad: {conteo.get('Alta_Rentabilidad', 0)} | Estándar: {conteo.get('Estandar', 0)} | "
            f"Riesgo Retraso: {conteo.get('Riesgo_Retraso', 0)} | {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            sub_s,
        ))
        img = _b64_a_imagen_rl(_grafica_weka_b64(w_info), width_in=6.9, max_height_in=2.4)
        if img:
            story.append(img)
            story.append(Spacer(1, 10))
        data = [["Fecha", "Modelo", "m²", "Venta ($)", "Días", "Clase Weka"]]
        for w in (w_info.get("muestra") or [])[:25]:
            data.append([str(w.get("fecha", "")), str(w.get("modelo", ""))[:26], f"{float(w.get('m2') or 0):.1f}", f"${float(w.get('venta') or 0):,.2f}", f"{w.get('dias', 0)} d", str(w.get("clase", ""))])
        t = Table(data, colWidths=[1.0 * inch, 2.3 * inch, 0.7 * inch, 1.1 * inch, 0.7 * inch, 1.1 * inch])
        t.setStyle(_estilo_tabla())
        story.append(t)

    else:
        path = os.path.join(REPORTS_DIR, "Reporte_02_Historico_MonteCarlo_Persilux.pdf")
        doc = SimpleDocTemplate(path, pagesize=letter, topMargin=40, bottomMargin=36)
        story.append(Paragraph("PERSILUX XALAPA — Reporte 2: Histórico Operativo y Monte Carlo", title_s))
        story.append(Paragraph(
            f"Iteraciones: {int(mc.get('iteraciones', 0)):,} | Venta Media: ${float(mc.get('venta_media', 0)):,.2f} | "
            f"Éxito Conjunto: {mc.get('prob_exito', 0)}%",
            sub_s,
        ))
        img = _b64_a_imagen_rl(mc.get("img"), width_in=6.9, max_height_in=2.5)
        if img:
            story.append(img)
            story.append(Spacer(1, 10))
        data = [["Fecha", "Modelo", "m²", "Venta ($)", "Flujo ($)", "Entrega"]]
        for op in (db_data.get("historico") or [])[:25]:
            data.append([str(op["fecha"]), str(op["modelo_nombre"])[:26], f"{float(op['m2']):.1f}", f"${float(op['venta']):,.2f}", f"${float(op['flujo']):,.2f}", f"{op['dias']} d"])
        t = Table(data, colWidths=[1.0 * inch, 2.3 * inch, 0.7 * inch, 1.1 * inch, 1.1 * inch, 0.7 * inch])
        t.setStyle(_estilo_tabla())
        story.append(t)

    doc.build(story)
    return path
