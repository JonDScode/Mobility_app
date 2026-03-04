"""
01_descargar_datos.py
━━━━━━━━━━━━━━━━━━━━
Descarga la matriz Origen-Destino para el día laborable y el festivo
usando pyspainmobility y guarda los resultados como Parquet en ./data/
"""

import os
import pandas as pd
from pyspainmobility import Mobility
import config

# ── Asegurar que la carpeta de salida existe ─────────────────────────────────
os.makedirs(config.OUTPUT_DIR, exist_ok=True)


def descargar_od(fecha: str) -> pd.DataFrame:
    """Descarga la OD de un solo día y la devuelve como DataFrame."""
    print(f"\n📥  Descargando datos OD para {fecha} …")
    mob = Mobility(
        version=2,
        zones="municipalities",
        start_date=fecha,
        end_date=fecha,
        output_directory=config.OUTPUT_DIR,
        backend="pandas",       # más compatible con Python 3.13
    )
    df = mob.get_od_data(keep_activity=False, return_df=True)
    print(f"   ✅  {len(df):,} filas descargadas.")
    return df


def filtrar_andalucia(df: pd.DataFrame) -> pd.DataFrame:
    """
    Filtra los registros donde el ORIGEN o el DESTINO pertenece a
    Sevilla (41xxx) o Málaga (29xxx).
    """
    prefijos = list(config.PROVINCIAS.values())          # ['41', '29']
    mascara_origen  = df["id_origin"].astype(str).str[:2].isin(prefijos)
    mascara_destino = df["id_destination"].astype(str).str[:2].isin(prefijos)
    df_and = df[mascara_origen | mascara_destino].copy()
    print(f"   🗺️   Registros Sevilla/Málaga: {len(df_and):,}")
    return df_and


def agregar_diario(df: pd.DataFrame) -> pd.DataFrame:
    """
    Suma los viajes de todas las horas del día para obtener totales diarios
    por par origen-destino.
    """
    return (
        df.groupby(["id_origin", "id_destination"], as_index=False)
          .agg(n_trips=("n_trips", "sum"),
               km_total=("trips_total_length_km", "sum"))
    )


def main():
    resultados = {}

    for tipo, fecha in [("laborable", config.FECHA_LABORABLE),
                        ("festivo",   config.FECHA_FESTIVO)]:
        df_raw = descargar_od(fecha)
        df_and = filtrar_andalucia(df_raw)
        df_dia = agregar_diario(df_and)
        df_dia["fecha"] = fecha
        df_dia["tipo_dia"] = tipo

        ruta = os.path.join(config.OUTPUT_DIR, f"od_{tipo}.parquet")
        df_dia.to_parquet(ruta, index=False)
        print(f"   💾  Guardado en {ruta}")
        resultados[tipo] = df_dia

    return resultados


if __name__ == "__main__":
    main()
