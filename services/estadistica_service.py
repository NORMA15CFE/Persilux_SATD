import base64
import io
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def _fig_to_b64(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=125, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def calc_pearson(historico: list, vx: str, vy: str) -> dict:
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
        return {
            "r": 0.0,
            "r2": 0.0,
            "n": len(historico),
            "lx": labels[vx],
            "ly": labels[vy],
            "desc": "Datos insuficientes para calcular correlación.",
            "img": None,
        }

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

    fuerza = (
        "muy fuerte" if abs(r) >= 0.8
        else ("moderada" if abs(r) >= 0.5 else ("débil" if abs(r) >= 0.3 else "nula"))
    )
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
        "img": _fig_to_b64(fig),
    }


def build_dashboard_6_graficas(db_data: dict, mat: dict, mc: dict) -> dict:
    hist = db_data["historico"]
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
        "total_ops": len(df),
    }

    gs = []

    g1 = df.groupby("mes", as_index=False)["venta"].sum().sort_values("mes")
    f1, a1 = plt.subplots(figsize=(4.6, 2.8))
    a1.plot(g1["mes"], g1["venta"], marker="o", color="#6A1B6A", lw=2.2)
    a1.fill_between(g1["mes"], g1["venta"], color="#6A1B6A", alpha=0.12)
    a1.set_title("1. Ventas Mensuales ($)", fontsize=9, fontweight="bold")
    a1.tick_params(axis="x", labelsize=7.5, rotation=20)
    a1.grid(True, linestyle=":", alpha=0.5)
    a1.spines["top"].set_visible(False); a1.spines["right"].set_visible(False)
    gs.append(_fig_to_b64(f1))

    g2 = df.groupby("modelo_nombre", as_index=False)["venta"].sum().sort_values("venta")
    f2, a2 = plt.subplots(figsize=(4.6, 2.8))
    a2.barh([x[:18] for x in g2["modelo_nombre"]], g2["venta"], color="#0F766E")
    a2.set_title("2. Ingresos por Modelo ($)", fontsize=9, fontweight="bold")
    a2.tick_params(axis="y", labelsize=7.5)
    a2.grid(True, axis="x", linestyle=":", alpha=0.5)
    a2.spines["top"].set_visible(False); a2.spines["right"].set_visible(False)
    gs.append(_fig_to_b64(f2))

    g3 = df.groupby("modelo_nombre", as_index=False)["m2"].sum().sort_values("m2", ascending=False).head(6)
    f3, a3 = plt.subplots(figsize=(4.6, 2.8))
    a3.bar(range(len(g3)), g3["m2"], color="#7E22CE")
    a3.set_xticks(range(len(g3)))
    a3.set_xticklabels([x[:12] for x in g3["modelo_nombre"]], fontsize=7.5, rotation=20)
    a3.set_title("3. Volumen Comercializado (m²)", fontsize=9, fontweight="bold")
    a3.grid(True, axis="y", linestyle=":", alpha=0.5)
    a3.spines["top"].set_visible(False); a3.spines["right"].set_visible(False)
    gs.append(_fig_to_b64(f3))

    filas = mat["filas"][:6]
    f4, a4 = plt.subplots(figsize=(4.6, 2.8))
    if filas:
        a4.barh([x["nombre"][:18] for x in filas][::-1], [x["puntaje"] for x in filas][::-1], color="#4338CA")
        a4.set_xlim(0, 10)
    a4.set_title("4. Ranking Matriz de Ponderación", fontsize=9, fontweight="bold")
    a4.tick_params(axis="y", labelsize=7.5)
    a4.grid(True, axis="x", linestyle=":", alpha=0.5)
    a4.spines["top"].set_visible(False); a4.spines["right"].set_visible(False)
    gs.append(_fig_to_b64(f4))

    g5 = df.groupby("mes", as_index=False)["flujo"].sum().sort_values("mes")
    f5, a5 = plt.subplots(figsize=(4.6, 2.8))
    a5.bar(g5["mes"], g5["flujo"], color="#0284C7")
    a5.set_title("5. Flujo de Caja Mensual ($)", fontsize=9, fontweight="bold")
    a5.tick_params(axis="x", labelsize=7.5, rotation=20)
    a5.grid(True, axis="y", linestyle=":", alpha=0.5)
    a5.spines["top"].set_visible(False); a5.spines["right"].set_visible(False)
    gs.append(_fig_to_b64(f5))

    f6, a6 = plt.subplots(figsize=(4.6, 2.8))
    a6.bar(
        ["Meta Venta", "Flujo Obj.", "Éxito Conj."],
        [mc["prob_venta"], mc["prob_flujo"], mc["prob_exito"]],
        color=["#6A1B6A", "#0F766E", "#16A34A"],
    )
    a6.set_ylim(0, 105)
    a6.set_title("6. Probabilidades Monte Carlo (%)", fontsize=9, fontweight="bold")
    a6.grid(True, axis="y", linestyle=":", alpha=0.5)
    a6.spines["top"].set_visible(False); a6.spines["right"].set_visible(False)
    gs.append(_fig_to_b64(f6))

    return {"ok": True, "kpis": kpis, "graficas": gs}