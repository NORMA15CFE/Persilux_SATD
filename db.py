import base64
import os
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "persilux.db"
LOGO_PATH = BASE_DIR / "static" / "img" / "persilux_logo.jpeg"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_logo_b64() -> str:
    if LOGO_PATH.exists():
        return base64.b64encode(LOGO_PATH.read_bytes()).decode("utf-8")
    return ""


def _sincronizar_usuarios_y_operaciones(conn: sqlite3.Connection) -> None:
    usuarios_objetivo = [
        ("usr-01", "Marco Salas", "MarcoSalas", generate_password_hash("Marco123"), "Gerente", 1, ""),
        ("usr-02", "Jazmin Trujillo", "JazminTrujillo", generate_password_hash("Jazmin123"), "Empleado", 1, ""),
        ("usr-03", "Paola Olmos", "PaoOlmos", generate_password_hash("Pao123"), "Empleado", 1, ""),
        ("usr-04", "Javier Rojas", "JavierRojas", generate_password_hash("Javier123"), "Empleado", 1, ""),
        ("usr-05", "Diana Rubi", "DianaRubi", generate_password_hash("Rubi123"), "Empleado", 1, ""),
    ]

    usernames_validos = [u[2] for u in usuarios_objetivo]

    # Verifica si ya existen exactamente los 5 usuarios esperados y sin extras
    actuales = [
        r["username"]
        for r in conn.execute("SELECT username FROM usuarios ORDER BY id").fetchall()
    ]
    if actuales != usernames_validos:
        conn.execute("DELETE FROM usuarios")
        conn.executemany(
            """
            INSERT INTO usuarios (id, nombre, username, password_hash, rol, activo, correo)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            usuarios_objetivo,
        )

    # Reparte todas las operaciones existentes entre los 5 usuarios nuevos
    ops = conn.execute("SELECT id, usuario FROM operaciones ORDER BY fecha ASC, id ASC").fetchall()
    if ops:
        for idx, op in enumerate(ops):
            nuevo_usuario = usernames_validos[idx % len(usernames_validos)]
            if op["usuario"] != nuevo_usuario:
                conn.execute(
                    "UPDATE operaciones SET usuario = ? WHERE id = ?",
                    (nuevo_usuario, op["id"]),
                )


def init_db() -> None:
    os.makedirs(BASE_DIR / "static" / "img", exist_ok=True)
    conn = get_conn()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                rol TEXT NOT NULL,
                activo INTEGER DEFAULT 1,
                correo TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS modelos (
                id TEXT PRIMARY KEY,
                codigo TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                categoria TEXT NOT NULL,
                material TEXT NOT NULL,
                precio_m2 REAL NOT NULL,
                tiempo_base INTEGER NOT NULL,
                margen_pct REAL DEFAULT 36.0,
                activo INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS criterios (
                id TEXT PRIMARY KEY,
                nombre TEXT NOT NULL,
                peso_pct REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS calificaciones (
                modelo_id TEXT NOT NULL,
                criterio_id TEXT NOT NULL,
                calificacion REAL NOT NULL,
                PRIMARY KEY (modelo_id, criterio_id)
            );

            CREATE TABLE IF NOT EXISTS operaciones (
                id TEXT PRIMARY KEY,
                fecha TEXT NOT NULL,
                modelo_id TEXT NOT NULL,
                modelo_nombre TEXT NOT NULL,
                m2 REAL NOT NULL,
                venta REAL NOT NULL,
                costo REAL NOT NULL,
                flujo REAL NOT NULL,
                dias INTEGER NOT NULL,
                usuario TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mc_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                iteraciones INTEGER NOT NULL,
                meta_venta REAL NOT NULL,
                flujo_obj REAL NOT NULL,
                variabilidad_m2 REAL NOT NULL,
                dias_min INTEGER NOT NULL,
                dias_max INTEGER NOT NULL
            );
            """
        )

        # Semilla base de modelos si la tabla está vacía
        if conn.execute("SELECT COUNT(*) AS c FROM modelos").fetchone()["c"] == 0:
            modelos_seed = [
                ("mod-1", "PER-01", "Enrollable Blackout", "Persianas", "Tela blackout térmica", 620.0, 5, 38.0, 1),
                ("mod-2", "PER-02", "Sheer Elegance Dual", "Persianas", "Doble tela traslúcida", 780.0, 6, 40.0, 1),
                ("mod-3", "PER-03", "Horizontal Aluminio 50mm", "Persianas", "Lámina aluminio reforzado", 510.0, 4, 35.0, 1),
                ("mod-4", "COR-01", "Cortina Ondulada Lino Natural", "Cortinas", "Lino importado con riel", 690.0, 6, 37.0, 1),
                ("mod-5", "PIS-01", "Piso Vinílico SPC Clic 5mm", "Pisos", "SPC resistencia agua", 540.0, 4, 34.0, 1),
                ("mod-6", "LAM-01", "Lambrín Decorativo WPC", "Lambrín", "WPC interior acanalado", 640.0, 5, 36.0, 1),
                ("mod-7", "PAP-01", "Papel Tapiz Vinílico Texturizado", "Papel Tapiz", "Vinil lavable alto tráfico", 420.0, 3, 42.0, 1),
            ]
            conn.executemany(
                """
                INSERT INTO modelos (id, codigo, nombre, categoria, material, precio_m2, tiempo_base, margen_pct, activo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                modelos_seed,
            )

        # Semilla base de criterios si la tabla está vacía
        if conn.execute("SELECT COUNT(*) AS c FROM criterios").fetchone()["c"] == 0:
            criterios_seed = [
                ("crit-1", "Margen y Rentabilidad", 35.0),
                ("crit-2", "Demanda y Rotación", 25.0),
                ("crit-3", "Tiempo de Entrega", 20.0),
                ("crit-4", "Facilidad de Instalación", 20.0),
            ]
            conn.executemany(
                "INSERT INTO criterios (id, nombre, peso_pct) VALUES (?, ?, ?)",
                criterios_seed,
            )

        # Semilla base de calificaciones si la tabla está vacía
        if conn.execute("SELECT COUNT(*) AS c FROM calificaciones").fetchone()["c"] == 0:
            modelos_ids = [r["id"] for r in conn.execute("SELECT id FROM modelos").fetchall()]
            criterios_ids = [r["id"] for r in conn.execute("SELECT id FROM criterios").fetchall()]
            for m_idx, mid in enumerate(modelos_ids):
                for c_idx, cid in enumerate(criterios_ids):
                    cal = round(min(10.0, max(6.0, 7.5 + ((m_idx + c_idx) % 4) * 0.6)), 1)
                    conn.execute(
                        "INSERT OR IGNORE INTO calificaciones (modelo_id, criterio_id, calificacion) VALUES (?, ?, ?)",
                        (mid, cid, cal),
                    )

        # Configuración Monte Carlo por defecto
        conn.execute(
            """
            INSERT OR IGNORE INTO mc_config (id, iteraciones, meta_venta, flujo_obj, variabilidad_m2, dias_min, dias_max)
            VALUES (1, 2000, 45000.0, 15000.0, 0.20, 3, 9)
            """
        )

        _sincronizar_usuarios_y_operaciones(conn)
        conn.commit()
    finally:
        conn.close()
