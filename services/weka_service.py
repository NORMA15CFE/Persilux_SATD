import os
from config import BASE_DIR

ARFF_PATH = os.path.join(BASE_DIR, "persilux_operaciones.arff")


def clasificar_operacion_j48(m2: float, venta: float, dias: int) -> str:
    """Reglas inducidas tipo árbol de decisión J48 para operaciones Make-to-Order."""
    if dias > 7:
        return "Riesgo_Retraso"
    if m2 >= 20.0 and venta >= 11000.0:
        return "Alta_Rentabilidad"
    return "Estandar"


def generar_arff_y_analisis(historico: list) -> dict:
    lineas = [
        "% Dataset generado automáticamente por SADT Persilux (SQLite -> Weka)",
        "@relation persilux_operaciones",
        "",
        "@attribute modelo string",
        "@attribute m2 numeric",
        "@attribute venta numeric",
        "@attribute costo numeric",
        "@attribute flujo numeric",
        "@attribute dias numeric",
        "@attribute clase_decision {Alta_Rentabilidad,Estandar,Riesgo_Retraso}",
        "",
        "@data",
    ]

    conteo = {"Alta_Rentabilidad": 0, "Estandar": 0, "Riesgo_Retraso": 0}
    filas_vista = []

    for op in historico:
        m2 = float(op["m2"])
        venta = float(op["venta"])
        costo = float(op["costo"])
        flujo = float(op["flujo"])
        dias = int(op["dias"])
        clase = clasificar_operacion_j48(m2, venta, dias)
        conteo[clase] += 1

        mod_clean = str(op["modelo_nombre"]).replace("'", "")
        lineas.append(f"'{mod_clean}',{m2:.2f},{venta:.2f},{costo:.2f},{flujo:.2f},{dias},{clase}")

        if len(filas_vista) < 15:
            filas_vista.append({
                "fecha": op["fecha"],
                "modelo": op["modelo_nombre"],
                "m2": m2,
                "venta": venta,
                "dias": dias,
                "clase": clase,
            })

    with open(ARFF_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")

    return {
        "arff_path": ARFF_PATH,
        "total": len(historico),
        "conteo": conteo,
        "muestra": filas_vista,
    }
