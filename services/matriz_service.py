def calc_matriz(db_data: dict) -> dict:
    modelos = [m for m in db_data["modelos"] if m.get("activo", 1)]
    criterios = db_data["criterios"]
    cals = db_data["calificaciones"]

    suma_pesos = sum(max(0.0, float(c["peso_pct"])) for c in criterios)
    pesos_norm = {
        c["id"]: (
            max(0.0, float(c["peso_pct"])) / suma_pesos
            if suma_pesos > 0
            else 1.0 / max(1, len(criterios))
        )
        for c in criterios
    }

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
            "precio_m2": float(m["precio_m2"]),
            "puntaje": round(total, 3),
            "detalle": det,
        })

    filas.sort(key=lambda x: x["puntaje"], reverse=True)
    for idx, f in enumerate(filas, 1):
        f["rank"] = idx

    return {
        "filas": filas,
        "suma_pesos": round(suma_pesos, 1),
        "mejor": filas[0] if filas else None,
    }