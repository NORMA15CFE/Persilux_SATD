import base64
import io
import tempfile
import uuid
from functools import wraps
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from flask import Flask, flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from config import GEMINI_API_KEY, GEMINI_MODEL, SECRET_KEY
from db import LOGO_PATH, get_conn, get_logo_b64, init_db
from services import (
    build_dashboard_6_graficas,
    calc_matriz,
    calc_montecarlo,
    calc_pearson,
    consultar_asistente_persilux,
    crear_pdf_reporte,
    generar_arff_y_analisis,
)

init_db()

app = Flask(__name__)
app.secret_key = SECRET_KEY


def obtener_logo_src() -> str:
    b64 = get_logo_b64()
    if b64:
        return f"data:image/jpeg;base64,{b64}"
    if LOGO_PATH.exists():
        raw = base64.b64encode(LOGO_PATH.read_bytes()).decode("utf-8")
        return f"data:image/jpeg;base64,{raw}"
    return ""


def fetch_all_db() -> dict:
    conn = get_conn()
    try:
        usuarios = [dict(r) for r in conn.execute("SELECT * FROM usuarios ORDER BY id").fetchall()]
        modelos = [dict(r) for r in conn.execute("SELECT * FROM modelos WHERE activo = 1 ORDER BY codigo").fetchall()]
        criterios = [dict(r) for r in conn.execute("SELECT * FROM criterios ORDER BY id").fetchall()]
        cal_rows = conn.execute("SELECT modelo_id, criterio_id, calificacion FROM calificaciones").fetchall()
        historico = [dict(r) for r in conn.execute("SELECT * FROM operaciones ORDER BY fecha DESC, id DESC").fetchall()]
        mc_row = conn.execute("SELECT * FROM mc_config WHERE id = 1").fetchone()
    finally:
        conn.close()

    calificaciones = {}
    for row in cal_rows:
        calificaciones.setdefault(row["modelo_id"], {})[row["criterio_id"]] = float(row["calificacion"])

    mc_params = dict(mc_row) if mc_row else {
        "iteraciones": 2000,
        "meta_venta": 45000.0,
        "flujo_obj": 15000.0,
        "variabilidad_m2": 0.20,
        "dias_min": 3,
        "dias_max": 9,
    }

    return {
        "usuarios": usuarios,
        "modelos": modelos,
        "criterios": criterios,
        "calificaciones": calificaciones,
        "historico": historico,
        "mc_params": mc_params,
    }


def fetch_bd_visor(tabla_solicitada: str | None = None) -> dict:
    conn = get_conn()
    try:
        nombres = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        tablas_info = []
        for nombre in nombres:
            total = conn.execute(f"SELECT COUNT(*) AS c FROM [{nombre}]").fetchone()["c"]
            tablas_info.append({"nombre": nombre, "total": total})

        activa = tabla_solicitada if tabla_solicitada in nombres else (nombres[0] if nombres else "")
        columnas = []
        filas = []
        if activa:
            cols_info = conn.execute(f"PRAGMA table_info([{activa}])").fetchall()
            columnas = [c["name"] for c in cols_info]
            raw_filas = conn.execute(f"SELECT * FROM [{activa}] LIMIT 100").fetchall()
            filas = [dict(r) for r in raw_filas]
    finally:
        conn.close()

    return {
        "tablas": tablas_info,
        "tabla_activa": activa,
        "columnas": columnas,
        "filas": filas,
    }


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
        db_data = fetch_all_db()
        uname = request.form.get("username", "").strip().lower()
        pw = request.form.get("password", "")
        for u in db_data["usuarios"]:
            if u["username"].lower() == uname and u.get("activo", 1) and check_password_hash(u["password_hash"], pw):
                session["user"] = {"id": u["id"], "nombre": u["nombre"], "username": u["username"], "rol": u["rol"]}
                return redirect(url_for("panel", sec="dashboard"))
        flash("Credenciales inválidas o cuenta inactiva.", "danger")
    return render_template("login.html", logo=obtener_logo_src())


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


@app.route("/app/<sec>")
@req_login
def panel(sec):
    db_data = fetch_all_db()
    mat = calc_matriz(db_data)
    mc = calc_montecarlo(db_data)
    dash = build_dashboard_6_graficas(db_data, mat, mc)
    vx = request.args.get("vx", "m2")
    vy = request.args.get("vy", "venta")
    pearson = calc_pearson(db_data["historico"], vx, vy)
    weka_data = generar_arff_y_analisis(db_data["historico"])
    bd_visor = fetch_bd_visor(request.args.get("tabla")) if sec == "bd" else None
    ia_respuesta = session.pop("ia_respuesta", None)
    return render_template(
        "panel.html",
        user=session["user"],
        sec=sec,
        db=db_data,
        mat=mat,
        mc=mc,
        dash=dash,
        pearson=pearson,
        weka=weka_data,
        bd_visor=bd_visor,
        vx=vx,
        vy=vy,
        ia_respuesta=ia_respuesta,
        gemini_configured=bool(GEMINI_API_KEY and GEMINI_API_KEY != "AQUI_VA_TU_API_KEY"),
        gemini_model=GEMINI_MODEL,
        logo=obtener_logo_src(),
    )


@app.route("/act/catalogo", methods=["POST"])
@req_login
def accion_catalogo():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="catalogo"))
    conn = get_conn()
    try:
        del_id = request.form.get("del_id")
        if del_id:
            conn.execute("UPDATE modelos SET activo = 0 WHERE id = ?", (del_id,))
            flash("Modelo desactivado del catálogo.", "info")
        else:
            nid = f"mod-{uuid.uuid4().hex[:5]}"
            conn.execute(
                """
                INSERT INTO modelos (id, codigo, nombre, categoria, material, precio_m2, tiempo_base, margen_pct, activo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    nid,
                    request.form.get("codigo", "").strip().upper(),
                    request.form.get("nombre", "").strip(),
                    request.form.get("categoria", "Persianas"),
                    request.form.get("material", "").strip(),
                    float(request.form.get("precio_m2", 500)),
                    int(request.form.get("tiempo_base", 5)),
                    36.0,
                ),
            )
            criterios = conn.execute("SELECT id FROM criterios").fetchall()
            for c in criterios:
                conn.execute(
                    "INSERT OR REPLACE INTO calificaciones (modelo_id, criterio_id, calificacion) VALUES (?, ?, 8.0)",
                    (nid, c["id"]),
                )
            flash("Modelo agregado al catálogo.", "success")
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for("panel", sec="catalogo"))


@app.route("/act/matriz", methods=["POST"])
@req_login
def accion_matriz():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="matriz"))
    conn = get_conn()
    try:
        criterios = conn.execute("SELECT id, peso_pct FROM criterios").fetchall()
        for c in criterios:
            nuevo_peso = float(request.form.get(f"peso_{c['id']}", c["peso_pct"]))
            conn.execute("UPDATE criterios SET peso_pct = ? WHERE id = ?", (nuevo_peso, c["id"]))

        modelos = conn.execute("SELECT id FROM modelos WHERE activo = 1").fetchall()
        for m in modelos:
            for c in criterios:
                val = float(request.form.get(f"cal_{m['id']}_{c['id']}", 8.0))
                conn.execute(
                    "INSERT OR REPLACE INTO calificaciones (modelo_id, criterio_id, calificacion) VALUES (?, ?, ?)",
                    (m["id"], c["id"], val),
                )
        conn.commit()
        flash("Matriz de ponderación actualizada.", "success")
    finally:
        conn.close()
    return redirect(url_for("panel", sec="matriz"))


@app.route("/act/mc", methods=["POST"])
@req_login
def accion_mc():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="montecarlo"))
    conn = get_conn()
    try:
        conn.execute(
            """
            UPDATE mc_config
            SET iteraciones = ?, meta_venta = ?, flujo_obj = ?, dias_min = ?, dias_max = ?
            WHERE id = 1
            """,
            (
                int(request.form.get("iteraciones", 2000)),
                float(request.form.get("meta_venta", 45000)),
                float(request.form.get("flujo_obj", 15000)),
                int(request.form.get("dias_min", 3)),
                int(request.form.get("dias_max", 9)),
            ),
        )
        conn.commit()
        flash("Simulación Monte Carlo actualizada.", "success")
    finally:
        conn.close()
    return redirect(url_for("panel", sec="montecarlo"))


@app.route("/act/historico", methods=["POST"])
@req_login
def accion_historico():
    conn = get_conn()
    try:
        mid = request.form.get("modelo_id")
        mod = conn.execute("SELECT * FROM modelos WHERE id = ?", (mid,)).fetchone()
        if mod:
            m2 = float(request.form.get("m2", 10))
            dias = int(request.form.get("dias", 5))
            venta = round(m2 * float(mod["precio_m2"]), 2)
            costo = round(venta * (1.0 - float(mod["margen_pct"]) / 100.0), 2)
            conn.execute(
                """
                INSERT INTO operaciones (id, fecha, modelo_id, modelo_nombre, m2, venta, costo, flujo, dias, usuario)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"op-{uuid.uuid4().hex[:6]}",
                    request.form.get("fecha", "2026-12-08"),
                    mid,
                    mod["nombre"],
                    m2,
                    venta,
                    costo,
                    round(venta - costo, 2),
                    dias,
                    session["user"]["username"],
                ),
            )
            conn.commit()
            flash("Operación registrada.", "success")
    finally:
        conn.close()
    return redirect(url_for("panel", sec="historico"))


@app.route("/act/asistente", methods=["POST"])
@req_login
def accion_asistente():
    pregunta = request.form.get("pregunta", "").strip()
    if pregunta:
        db_data = fetch_all_db()
        mat = calc_matriz(db_data)
        mc = calc_montecarlo(db_data)
        dash = build_dashboard_6_graficas(db_data, mat, mc)
        pearson = calc_pearson(db_data["historico"], "m2", "venta")

        resumen = {
            "kpis_historico": dash.get("kpis", {}),
            "mejor_modelo_matriz": mat["mejor"] if mat.get("mejor") else None,
            "ranking_matriz": [{"rank": f["rank"], "nombre": f["nombre"], "puntaje": f["puntaje"]} for f in mat["filas"]],
            "montecarlo": {k: v for k, v in mc.items() if k != "img"},
            "correlacion_m2_venta": {k: v for k, v in pearson.items() if k != "img"},
        }
        session["ia_respuesta"] = consultar_asistente_persilux(pregunta, resumen)
    return redirect(url_for("panel", sec="asistente"))


@app.route("/act/usuarios", methods=["POST"])
@req_login
def accion_usuarios():
    if session["user"]["rol"] != "Gerente":
        return redirect(url_for("panel", sec="usuarios"))
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT INTO usuarios (id, nombre, username, password_hash, rol, activo, correo)
            VALUES (?, ?, ?, ?, ?, 1, '')
            """,
            (
                f"usr-{uuid.uuid4().hex[:5]}",
                request.form.get("nombre", "").strip(),
                request.form.get("username", "").strip().lower(),
                generate_password_hash(request.form.get("password", "123456")),
                request.form.get("rol", "Empleado"),
            ),
        )
        conn.commit()
        flash("Usuario creado.", "success")
    finally:
        conn.close()
    return redirect(url_for("panel", sec="usuarios"))


def crear_pdf_dashboard(dash: dict, usuario: dict) -> str:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.close()
    kpis = dash.get("kpis", {})

    with PdfPages(tmp.name) as pdf:
        fig = plt.figure(figsize=(11.69, 8.27))
        fig.patch.set_facecolor("white")
        fig.suptitle("SATD Persilux — Dashboard Ejecutivo", fontsize=16, fontweight="bold", color="#6A1B6A", y=0.96)
        plt.figtext(
            0.5, 0.915,
            f"Generado por: {usuario.get('nombre', '')} ({usuario.get('rol', '')})  |  Operaciones analizadas: {kpis.get('total_ops', 0)}",
            ha="center", fontsize=9.5, color="#475569"
        )

        resumen_kpis = (
            f"Ventas Totales: ${kpis.get('ventas', 0):,.2f}     |     "
            f"Flujo de Caja: ${kpis.get('flujo', 0):,.2f}     |     "
            f"Total m²: {kpis.get('m2', 0)} m²\n"
            f"Entrega Promedio: {kpis.get('dias', 0)} días     |     "
            f"Mejor Modelo: {kpis.get('top_modelo', 'N/D')}     |     "
            f"Éxito Monte Carlo: {kpis.get('prob_exito', 0)}%"
        )
        plt.figtext(
            0.5, 0.83, resumen_kpis, ha="center", va="center", fontsize=10,
            bbox=dict(boxstyle="round,pad=0.6", facecolor="#F8FAFC", edgecolor="#6A1B6A", linewidth=1.2)
        )

        graficas = dash.get("graficas", [])
        for idx, g_b64 in enumerate(graficas[:2]):
            ax = fig.add_subplot(1, 2, idx + 1)
            ax.set_position([0.05 + idx * 0.48, 0.08, 0.44, 0.65])
            img = mpimg.imread(io.BytesIO(base64.b64decode(g_b64)), format="png")
            ax.imshow(img)
            ax.axis("off")

        pdf.savefig(fig)
        plt.close(fig)

        if len(graficas) > 2:
            fig2 = plt.figure(figsize=(11.69, 8.27))
            fig2.patch.set_facecolor("white")
            fig2.suptitle("SATD Persilux — Indicadores Complementarios", fontsize=14, fontweight="bold", color="#6A1B6A", y=0.96)
            for idx, g_b64 in enumerate(graficas[2:6]):
                ax = fig2.add_subplot(2, 2, idx + 1)
                img = mpimg.imread(io.BytesIO(base64.b64decode(g_b64)), format="png")
                ax.imshow(img)
                ax.axis("off")
            plt.tight_layout(rect=[0.02, 0.02, 0.98, 0.93])
            pdf.savefig(fig2)
            plt.close(fig2)

    return tmp.name


@app.route("/pdf/<tipo>")
@req_login
def descargar_pdf(tipo):
    db_data = fetch_all_db()
    mat = calc_matriz(db_data)
    mc = calc_montecarlo(db_data)
    if tipo == "dashboard":
        dash = build_dashboard_6_graficas(db_data, mat, mc)
        pdf_path = crear_pdf_dashboard(dash, session["user"])
        return send_file(pdf_path, as_attachment=True, download_name="SATD_Persilux_Dashboard_Ejecutivo.pdf")
    weka_data = generar_arff_y_analisis(db_data["historico"]) if tipo == "3" else None
    pdf_path = crear_pdf_reporte(tipo, db_data, mat, mc, session["user"], weka_data=weka_data)
    return send_file(pdf_path, as_attachment=True)


if __name__ == "__main__":
    print("=== SATD PERSILUX ===")
    print("Abre en tu navegador: http://127.0.0.1:5000")
    app.run(debug=True, host="127.0.0.1", port=5000)
    