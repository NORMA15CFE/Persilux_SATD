import base64
import hashlib
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def _fig_to_b64(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=115, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def _semilla_dinamica(db_data: dict) -> int:
    hist = db_data.get("historico") or []
    modelos = db_data.get("modelos") or []
    params = db_data.get("mc_params") or {}
    firma = (
        f"{len(hist)}|{sum(float(x.get('venta') or 0) for x in hist):.2f}|"
        f"{sum(float(x.get('m2') or 0) for x in hist):.2f}|{len(modelos)}|"
        f"{sum(float(m.get('precio_m2') or 0) for m in modelos):.2f}|"
        f"{params.get('iteraciones')}|{params.get('meta_venta')}|{params.get('flujo_obj')}|"
        f"{params.get('dias_min')}|{params.get('dias_max')}"
    )
    return int(hashlib.sha256(firma.encode("utf-8")).hexdigest()[:8], 16)


def calc_montecarlo(db_data: dict) -> dict:
    p = db_data.get("mc_params") or {}
    iters = max(200, min(int(p.get("iteraciones", 2000)), 15000))
    meta_v = float(p.get("meta_venta", 45000.0))
    flujo_o = float(p.get("flujo_obj", 15000.0))
    var_m2 = float(p.get("variabilidad_m2", 0.20))
    d_min = int(p.get("dias_min", 3))
    d_max = int(p.get("dias_max", 9))
    if d_max < d_min:
        d_min, d_max = d_max, d_min

    rng = np.random.default_rng(_semilla_dinamica(db_data))
    hist = db_data.get("historico") or []
    activos = [m for m in (db_data.get("modelos") or []) if m.get("activo", 1)]

    if hist:
        df = pd.DataFrame(hist)
        m2_mean = max(5.0, float(df["m2"].mean()))
        dias_mean = float(df["dias"].mean())
        margen_hist = df[df["venta"] > 0]
        if not margen_hist.empty and "flujo" in margen_hist.columns:
            margen_prom = float(np.clip((margen_hist["flujo"] / margen_hist["venta"]).mean(), 0.10, 0.85))
        else:
            margen_prom = float(np.mean([m["margen_pct"] / 100.0 for m in activos])) if activos else 0.37
        precio_prom = float(np.mean([m["precio_m2"] for m in activos])) if activos else max(250.0, float(df["venta"].mean()) / m2_mean)
        pedidos_base = max(3, min(14, int(round(len(df) / 3)) if len(df) >= 9 else 6))
    else:
        m2_mean, dias_mean = 20.0, (d_min + d_max) / 2.0
        precio_prom = float(np.mean([m["precio_m2"] for m in activos])) if activos else 600.0
        margen_prom = float(np.mean([m["margen_pct"] / 100.0 for m in activos])) if activos else 0.37
        pedidos_base = 6

    n_slots = max(pedidos_base + 3, 7)
    pedidos = rng.integers(max(1, pedidos_base - 2), pedidos_base + 3, size=iters)
    m2_mat = np.clip(rng.normal(m2_mean, max(1.0, m2_mean * var_m2), size=(iters, n_slots)), 2.0, None)
    mask = np.arange(n_slots)[None, :] < pedidos[:, None]
    ventas = np.sum(m2_mat * mask, axis=1) * precio_prom * np.clip(rng.normal(1.0, 0.08, size=iters), 0.75, 1.30)
    flujos = ventas * margen_prom
    dias = np.clip(rng.normal(np.clip(dias_mean, d_min, d_max), 1.3, size=iters), d_min, d_max)

    prob_v = round(float(np.mean(ventas >= meta_v) * 100), 1)
    prob_f = round(float(np.mean(flujos >= flujo_o) * 100), 1)
    prob_ok = round(float(np.mean((ventas >= meta_v) & (flujos >= flujo_o)) * 100), 1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.8, 3.1))
    ax1.hist(ventas, bins=28, color="#6A1B6A", alpha=0.82, edgecolor="#FFF")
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
        "img": _fig_to_b64(fig),
    }
