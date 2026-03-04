"""
02_analisis_pendularidad.py
━━━━━━━━━━━━━━━━━━━━━━━━━━
Analiza los flujos OD y responde a los retos del proyecto:

  1. Top-N municipios que más personas envían a la capital (laborable vs festivo)
  2. Detección de "pueblos dormitorio" (≥80 % de viajes salientes a la capital)
  3. Comparación laborable / festivo → ¿cambia el patrón hacia zonas de ocio?
"""

import os
import pandas as pd
import config

# ── Códigos INE conocidos (costeros / ocio en Málaga) ───────────────────────
# Añade aquí más si quieres enriquecer el análisis
MUNICIPIOS_OCIO = {
    "29069": "Marbella",
    "29901": "Torremolinos",
    "29067": "Málaga capital",
    "29032": "Benalmádena",
    "29067": "Málaga",
    "29083": "Nerja",
}


def cargar_od(tipo_dia: str) -> pd.DataFrame:
    ruta = os.path.join(config.OUTPUT_DIR, f"od_{tipo_dia}.parquet")
    if not os.path.exists(ruta):
        raise FileNotFoundError(
            f"No se encontró {ruta}. Ejecuta primero 01_descargar_datos.py"
        )
    return pd.read_parquet(ruta)


def viajes_hacia_capital(df: pd.DataFrame, cod_capital: str) -> pd.DataFrame:
    """
    Devuelve un DataFrame con los municipios de origen que más viajes
    enviaron hacia 'cod_capital', ordenados de mayor a menor.
    """
    df_cap = df[df["id_destination"] == cod_capital].copy()
    df_cap = df_cap[df_cap["id_origin"] != cod_capital]   # excluir viajes internos
    return df_cap.sort_values("n_trips", ascending=False)


def detectar_pueblos_dormitorio(df: pd.DataFrame,
                                cod_capital: str,
                                umbral: float = config.UMBRAL_PENDULARIDAD,
                                prefijo_prov: str = None) -> pd.DataFrame:
    """
    Identifica municipios donde >= 'umbral'*100 % de sus viajes totales
    tienen como destino la capital.  Filtra por prefijo de provincia si se indica.
    """
    # Total de viajes emitidos por cada municipio
    total_salientes = (
        df.groupby("id_origin")["n_trips"].sum().rename("total_salientes")
    )

    # Viajes hacia la capital
    hacia_capital = (
        df[df["id_destination"] == cod_capital]
          .groupby("id_origin")["n_trips"].sum()
          .rename("viajes_a_capital")
    )

    combo = pd.concat([total_salientes, hacia_capital], axis=1).dropna()
    combo["pct_capital"] = combo["viajes_a_capital"] / combo["total_salientes"]

    dormitorios = combo[combo["pct_capital"] >= umbral].copy()

    if prefijo_prov:
        dormitorios = dormitorios[
            dormitorios.index.astype(str).str.startswith(prefijo_prov)
        ]

    return dormitorios.sort_values("pct_capital", ascending=False)


def comparar_laborable_festivo(df_lab: pd.DataFrame,
                               df_fes: pd.DataFrame,
                               cod_capital: str,
                               nombre_capital: str,
                               top_n: int = config.TOP_N) -> None:
    """
    Imprime el ranking Top-N para laborable y festivo y destaca cambios.
    """
    sep = "─" * 60

    print(f"\n{'═'*60}")
    print(f"  🏙️  CAPITAL: {nombre_capital}  ({cod_capital})")
    print(f"{'═'*60}")

    ranking_lab = viajes_hacia_capital(df_lab, cod_capital).head(top_n)
    ranking_fes = viajes_hacia_capital(df_fes, cod_capital).head(top_n)

    print(f"\n📅  DÍA LABORABLE  ({config.FECHA_LABORABLE})")
    print(sep)
    print(ranking_lab[["id_origin", "n_trips", "km_total"]].to_string(index=False))

    print(f"\n🎉  FESTIVO  ({config.FECHA_FESTIVO})")
    print(sep)
    print(ranking_fes[["id_origin", "n_trips", "km_total"]].to_string(index=False))

    # ── Cambios en el ranking ─────────────────────────────────────────────────
    top_lab = set(ranking_lab["id_origin"].tolist())
    top_fes = set(ranking_fes["id_origin"].tolist())
    nuevos  = top_fes - top_lab
    salen   = top_lab - top_fes

    print(f"\n🔄  CAMBIOS en el Top-{top_n}:")
    if nuevos:
        for cod in nuevos:
            etiqueta = MUNICIPIOS_OCIO.get(cod, cod)
            print(f"   ➕  {etiqueta} ({cod}) ENTRA en festivo")
    if salen:
        for cod in salen:
            etiqueta = MUNICIPIOS_OCIO.get(cod, cod)
            print(f"   ➖  {etiqueta} ({cod}) SALE en festivo")
    if not nuevos and not salen:
        print("   ✅  El patrón NO cambia entre laborable y festivo.")

    # ── Detección de ocio / costa ─────────────────────────────────────────────
    destinos_ocio_en_fes = set(ranking_fes["id_origin"]) & set(MUNICIPIOS_OCIO.keys())
    if destinos_ocio_en_fes:
        print(f"\n🏖️  Municipios de ocio/costa que aparecen en festivo: "
              f"{', '.join(MUNICIPIOS_OCIO[c] for c in destinos_ocio_en_fes)}")


def main():
    df_lab = cargar_od("laborable")
    df_fes = cargar_od("festivo")

    print("\n" + "═"*60)
    print("  ANÁLISIS DE FLUJOS Y PUEBLOS DORMITORIO")
    print("  Sevilla & Málaga — pyspainmobility")
    print("═"*60)

    # ── 1. Comparativa laborable vs festivo por capital ──────────────────────
    for nombre, cod_capital in config.CAPITALES.items():
        comparar_laborable_festivo(df_lab, df_fes, cod_capital, nombre)

    # ── 2. Pueblos dormitorio (día laborable) ────────────────────────────────
    print(f"\n\n{'═'*60}")
    print(f"  🌙  PUEBLOS DORMITORIO (laborable, umbral={config.UMBRAL_PENDULARIDAD:.0%})")
    print(f"{'═'*60}")

    for nombre, (prefijo, cod_capital) in zip(
        config.CAPITALES.keys(),
        zip(config.PROVINCIAS.values(), config.CAPITALES.values())
    ):
        dormitorios = detectar_pueblos_dormitorio(
            df_lab, cod_capital,
            umbral=config.UMBRAL_PENDULARIDAD,
            prefijo_prov=prefijo
        )
        print(f"\n  Provincia de {nombre}:")
        if dormitorios.empty:
            print("   (ninguno supera el umbral)")
        else:
            print(dormitorios.reset_index().rename(
                columns={"id_origin": "Municipio"}
            ).to_string(index=False))

    # ── 3. Exportar tabla resumen para Looker Studio ─────────────────────────
    frames = []
    for tipo_dia, df in [("laborable", df_lab), ("festivo", df_fes)]:
        tmp = df.rename(columns={
            "id_origin":      "Municipio_Origen",
            "id_destination": "Municipio_Destino",
            "n_trips":        "Total_Viajes",
            "km_total":       "Total_Km",
        })
        tmp["Tipo_Dia"] = tipo_dia
        frames.append(tmp)

    df_dashboard = pd.concat(frames, ignore_index=True)
    ruta_csv  = os.path.join(config.OUTPUT_DIR, "flujos_dashboard.csv")
    df_dashboard.to_csv(ruta_csv, index=False)
    print(f"\n\n📊  CSV para dashboard guardado en: {ruta_csv}")
    print(f"     Columnas: {list(df_dashboard.columns)}")


if __name__ == "__main__":
    main()
