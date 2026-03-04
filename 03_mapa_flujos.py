"""
03_mapa_flujos.py  —  andalucia-mobility-viz
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Mini-utilidad open-source que pinta un mapa interactivo de flechas (flujos)
usando Folium.  Puede importarse como módulo o ejecutarse directamente.

Uso como módulo:
    from visualize_flows import plot_flow_map
    plot_flow_map(df_od, gdf_municipios, output_html="mapa.html")
"""

from __future__ import annotations

import os
import math
import requests
import pandas as pd
import geopandas as gpd
import folium
from folium.plugins import MiniMap, Fullscreen
import config


# ─────────────────────────────────────────────────────────────────────────────
# 1.  DESCARGA DEL MAPA BASE (WFS Junta de Andalucía)
# ─────────────────────────────────────────────────────────────────────────────

def _intentar_wfs_ieca() -> gpd.GeoDataFrame | None:
    """
    Intento 1 — WFS IECA (Junta de Andalucía).
    Usa paginación para evitar timeouts por petición masiva.
    """
    print("   🌐  [1/3] Intentando WFS IECA (Junta de Andalucía) …")
    params = {
        "service":      "WFS",
        "version":      "2.0.0",
        "request":      "GetFeature",
        "typeName":     config.WFS_LAYER,
        "outputFormat": "application/json",
        "count":        "200",          # paginación: máx 200 por petición
        "startIndex":   "0",
    }
    frames = []
    pagina = 0
    while True:
        params["startIndex"] = str(pagina * 200)
        try:
            resp = requests.get(config.WFS_URL, params=params, timeout=30)
            resp.raise_for_status()
            if not resp.content:
                print(f"      ⚠️  Respuesta vacía en página {pagina}.")
                break
            data = resp.json()
            features = data.get("features", [])
            if not features:
                break
            frames.append(gpd.GeoDataFrame.from_features(features, crs="EPSG:25830"))
            print(f"      �  Página {pagina}: {len(features)} municipios")
            if len(features) < 200:
                break
            pagina += 1
        except Exception as e:
            print(f"      ❌  Error en página {pagina}: {e}")
            break

    if not frames:
        return None
    gdf = pd.concat(frames, ignore_index=True)
    return gpd.GeoDataFrame(gdf, crs="EPSG:25830").to_crs("EPSG:4326")


def _intentar_gpkg_junta() -> gpd.GeoDataFrame | None:
    """
    Intento 2 — GPKG oficial DERA (Junta de Andalucía / IECA).
    Descarga el ZIP con el GeoPackage de Límites Administrativos y extrae
    la capa de municipios.  Licencia CC BY 4.0.

    Fuente:
      https://www.juntadeandalucia.es/datosabiertos/portal/dataset/
      datos-espaciales-de-referencia-andalucia-dera
    """
    import zipfile, io, tempfile, shutil

    URL_ZIP = (
        "https://www.juntadeandalucia.es/institutodeestadisticaycartografia"
        "/dega/sites/default/files/datos/"
        "094-dera-13-limites-administrativos-gpkg.zip"
    )
    # Nombres posibles de la capa de municipios dentro del GPKG
    CAPAS_MUNICIPIOS = [
        "v_municipios_and", "municipios", "municipios_and",
        "lim_municipios", "t02_municipios",
    ]

    print("   🌐  [2/3] Descargando GPKG DERA — Límites Administrativos …")
    try:
        resp = requests.get(URL_ZIP, timeout=120,
                            headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        print(f"      📦  ZIP descargado ({len(resp.content)/1024/1024:.1f} MB)")

        # Extraer en carpeta temporal
        tmp_dir = tempfile.mkdtemp()
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            zf.extractall(tmp_dir)

        # Buscar el archivo .gpkg dentro del ZIP
        gpkg_files = []
        for root, dirs, files in os.walk(tmp_dir):
            for f in files:
                if f.lower().endswith(".gpkg"):
                    gpkg_files.append(os.path.join(root, f))

        if not gpkg_files:
            print("      ❌  No se encontró ningún .gpkg en el ZIP.")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return None

        gpkg_path = gpkg_files[0]
        print(f"      📂  GPKG encontrado: {os.path.basename(gpkg_path)}")

        # Listar capas disponibles
        import fiona
        capas_disponibles = fiona.listlayers(gpkg_path)
        print(f"      📋  Capas disponibles: {capas_disponibles}")

        # Intentar cargar la capa de municipios
        capa_elegida = None
        for capa in CAPAS_MUNICIPIOS:
            if capa in capas_disponibles:
                capa_elegida = capa
                break
        # Si no coincide ningún nombre conocido, coger la que contenga "muni"
        if capa_elegida is None:
            for c in capas_disponibles:
                if "muni" in c.lower():
                    capa_elegida = c
                    break
        # Último recurso: primera capa disponible
        if capa_elegida is None and capas_disponibles:
            capa_elegida = capas_disponibles[0]

        if capa_elegida is None:
            print("      ❌  No se encontró capa de municipios en el GPKG.")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return None

        print(f"      ✅  Leyendo capa: '{capa_elegida}'")
        gdf = gpd.read_file(gpkg_path, layer=capa_elegida)
        shutil.rmtree(tmp_dir, ignore_errors=True)

        # Normalizar CRS a WGS84
        if gdf.crs is None:
            gdf = gdf.set_crs("EPSG:25830")
        gdf = gdf.to_crs("EPSG:4326")

        print(f"      ✅  {len(gdf)} geometrías cargadas.")
        print(f"      📋  Columnas: {list(gdf.columns)}")
        return gdf

    except Exception as e:
        print(f"      ❌  Error descargando GPKG DERA: {e}")
        return None


def _intentar_naturalearth() -> gpd.GeoDataFrame:
    """
    Intento 3 — Natural Earth / geopandas datasets (siempre disponible offline).
    Nivel de provincias, no municipios, pero garantiza que el mapa funcione.
    Usamos centroides de capitales de provincia hardcodeados como fallback final.
    """
    print("   🌐  [3/3] Usando centroides hardcodeados (fallback offline) …")
    # Centroides aproximados de municipios clave de Sevilla y Málaga
    data = {
        "cod_ine": [
            "41091","41038","41004","41081","41021","41060","41003","41013",
            "41055","41071","41089","41902","41063","41006","41015",
            "29067","29007","29901","29032","29069","29083","29082_AM",
            "29054","29080","29013","29059","29015","29038",
        ],
        "nombre": [
            "Sevilla","Dos Hermanas","Alcalá de Guadaíra","Utrera","Carmona",
            "Mairena del Aljarafe","Alcalá del Río","Bormujos","Lebrija",
            "San Juan de Aznalfarache","Tomares","Camas","Morón de la Frontera",
            "Almensilla","Brenes",
            "Málaga","Alhaurín de la Torre","Torremolinos","Benalmádena",
            "Marbella","Nerja","Rincón de la Victoria",
            "Estepona","Mijas","Antequera","Ronda","Cártama","Coín",
        ],
        "lat": [
            37.3886, 37.2800, 37.3389, 37.1833, 37.4667, 37.3333, 37.5167,
            37.3667, 36.9167, 37.3667, 37.3956, 37.4000, 37.1167, 37.3500,
            37.5500,
            36.7202, 36.6667, 36.6167, 36.5833, 36.5100, 36.7500, 36.7167,
            36.4167, 36.5969, 37.0167, 36.7500, 36.7167, 36.6667,
        ],
        "lon": [
            -5.9823, -5.9200, -5.8392, -5.7833, -4.6333, -6.0667, -5.9833,
            -6.0500, -6.0000, -6.0500, -6.0289, -6.0167, -5.4500, -6.1167,
            -5.8833,
            -4.4203, -4.5833, -4.5000, -4.5167, -4.8833, -3.8667, -4.2667,
            -5.1333, -4.6364, -4.5667, -5.1667, -4.6500, -4.7667,
        ],
    }
    df_pts = pd.DataFrame(data)
    gdf = gpd.GeoDataFrame(
        df_pts,
        geometry=gpd.points_from_xy(df_pts["lon"], df_pts["lat"]),
        crs="EPSG:4326",
    )
    # Añadir buffer pequeño para simular polígono (proyectamos primero)
    gdf = gdf.to_crs("EPSG:3857")
    gdf["geometry"] = gdf.geometry.buffer(5000)   # 5 km en metros
    gdf = gdf.to_crs("EPSG:4326")
    print(f"      ✅  {len(gdf)} centroides cargados (modo fallback).")
    return gdf


def descargar_mapa_andalucia() -> gpd.GeoDataFrame:
    """
    Descarga los polígonos municipales de Andalucía.
    Intenta 3 fuentes en orden de preferencia con caché local.
    """
    cache = os.path.join(config.OUTPUT_DIR, "municipios_andalucia.parquet")
    if os.path.exists(cache):
        print("   📦  Cargando mapa desde caché local …")
        return gpd.read_parquet(cache)

    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    # Intento 1: WFS IECA con paginación
    gdf = _intentar_wfs_ieca()

    # Intento 2: GPKG DERA Junta de Andalucía
    if gdf is None or len(gdf) == 0:
        gdf = _intentar_gpkg_junta()

    # Intento 3: centroides hardcodeados (siempre funciona)
    if gdf is None or len(gdf) == 0:
        gdf = _intentar_naturalearth()
    else:
        gdf.to_parquet(cache)
        print(f"   ✅  {len(gdf)} municipios cargados y cacheados.")

    return gdf


# ─────────────────────────────────────────────────────────────────────────────
# 2.  FUNCIÓN PÚBLICA: plot_flow_map  (the "mini-library" function)
# ─────────────────────────────────────────────────────────────────────────────

def plot_flow_map(
    df_od: pd.DataFrame,
    gdf: gpd.GeoDataFrame,
    cod_capital: str,
    nombre_capital: str,
    top_n: int = 15,
    output_html: str = "mapa_flujos.html",
    title: str = "Flujos de movilidad",
) -> str:
    """
    Dibuja un mapa interactivo de flechas de flujo sobre Folium.

    Parameters
    ----------
    df_od : DataFrame con columnas [id_origin, id_destination, n_trips]
    gdf   : GeoDataFrame con columnas [cod_ine / ID, geometry]
    cod_capital : código INE de la capital destino
    nombre_capital : nombre legible de la capital
    top_n : cuántos flujos (por origen) representar
    output_html : ruta de salida del fichero HTML
    title : título del mapa

    Returns
    -------
    Ruta del fichero HTML generado.
    """
    # -- Detectar columna de código INE en el GeoDataFrame -------------------
    posibles_cols_ine = ["cod_mun", "cod_ine", "codine", "CODINE", "COD_INE",
                         "municipio", "id", "ID", "CMUN", "CUMUN", "codigo"]
    col_ine = None
    for c in posibles_cols_ine:
        if c in gdf.columns:
            col_ine = c
            break
    if col_ine is None:
        print(f"   ⚠️  Columnas disponibles en GeoDataFrame: {list(gdf.columns)}")
        raise ValueError(
            "No se encontró columna de código INE en el GeoDataFrame. "
            f"Columnas disponibles: {list(gdf.columns)}"
        )

    # Normalizar el índice a string para cruzar con los códigos OD
    gdf = gdf.copy()
    gdf[col_ine] = gdf[col_ine].astype(str).str.strip()

    # -- Calcular centroide de cada municipio (proyectar para evitar warnings) -
    # Si el GDF ya tiene columnas lat/lon (modo fallback), usarlas directamente
    if "lat" in gdf.columns and "lon" in gdf.columns:
        centroids = gdf.set_index(col_ine)[["lat", "lon", "geometry"]].copy()
    else:
        centroids = gdf.set_index(col_ine)[["geometry"]].copy()
        centroids_proj = centroids.to_crs("EPSG:3857")
        pts_4326 = centroids_proj.geometry.centroid.to_crs("EPSG:4326")
        centroids["lat"] = pts_4326.y
        centroids["lon"] = pts_4326.x

    # -- Filtrar flujos hacia la capital --------------------------------------
    flujos = (
        df_od[df_od["id_destination"] == cod_capital]
        .query("id_origin != @cod_capital")
        .sort_values("n_trips", ascending=False)
        .head(top_n)
    )

    if flujos.empty:
        print(f"   ⚠️  Sin flujos hacia {nombre_capital} con los datos disponibles.")
        return ""

    # -- Coordenadas de la capital --------------------------------------------
    try:
        lat_cap = centroids.loc[cod_capital, "lat"]
        lon_cap = centroids.loc[cod_capital, "lon"]
    except KeyError:
        print(f"   ⚠️  No se encontró la capital {cod_capital} en el GeoDataFrame.")
        return ""

    # -- Crear mapa Folium ----------------------------------------------------
    mapa = folium.Map(
        location=[lat_cap, lon_cap],
        zoom_start=9,
        tiles="CartoDB positron",
    )
    MiniMap().add_to(mapa)
    Fullscreen().add_to(mapa)

    # Título
    title_html = f"""
        <h3 style="position:fixed; top:10px; left:50%; transform:translateX(-50%);
                   z-index:9999; background:white; padding:6px 14px;
                   border-radius:8px; box-shadow:2px 2px 6px rgba(0,0,0,.3);
                   font-family:sans-serif;">{title}</h3>
    """
    mapa.get_root().html.add_child(folium.Element(title_html))

    max_trips = flujos["n_trips"].max()

    for _, row in flujos.iterrows():
        orig = str(row["id_origin"])
        if orig not in centroids.index:
            continue
        lat_o = centroids.loc[orig, "lat"]
        lon_o = centroids.loc[orig, "lon"]

        # Grosor proporcional al número de viajes (1-8 px)
        peso = 1 + 7 * (row["n_trips"] / max_trips)
        opacidad = 0.4 + 0.5 * (row["n_trips"] / max_trips)

        # Línea de flujo
        folium.PolyLine(
            locations=[[lat_o, lon_o], [lat_cap, lon_cap]],
            weight=peso,
            color="#E05A2B",
            opacity=opacidad,
            tooltip=(
                f"<b>{orig}</b> → {nombre_capital}<br>"
                f"Viajes: {row['n_trips']:,.0f}"
            ),
        ).add_to(mapa)

        # Marcador en el origen
        folium.CircleMarker(
            location=[lat_o, lon_o],
            radius=4 + 6 * (row["n_trips"] / max_trips),
            color="#2B7BE0",
            fill=True,
            fill_opacity=0.7,
            tooltip=f"{orig}: {row['n_trips']:,.0f} viajes",
        ).add_to(mapa)

    # Marcador de la capital
    folium.Marker(
        location=[lat_cap, lon_cap],
        tooltip=f"Capital: {nombre_capital}",
        icon=folium.Icon(color="red", icon="star"),
    ).add_to(mapa)

    mapa.save(output_html)
    print(f"   🗺️   Mapa guardado en: {output_html}")
    return output_html


# ─────────────────────────────────────────────────────────────────────────────
# 3.  SCRIPT PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────

def main():
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    # Cargar datos OD
    ruta_lab = os.path.join(config.OUTPUT_DIR, "od_laborable.parquet")
    ruta_fes = os.path.join(config.OUTPUT_DIR, "od_festivo.parquet")

    if not os.path.exists(ruta_lab):
        raise FileNotFoundError(
            "No se encontraron datos OD. Ejecuta primero 01_descargar_datos.py"
        )

    df_lab = pd.read_parquet(ruta_lab)
    df_fes = pd.read_parquet(ruta_fes)

    # Descargar mapa base
    gdf = descargar_mapa_andalucia()
    print(f"   ℹ️   Columnas GeoDataFrame: {list(gdf.columns)}")

    # Generar mapas para cada capital y tipo de día
    for nombre, cod_capital in config.CAPITALES.items():
        for tipo_dia, df in [("laborable", df_lab), ("festivo", df_fes)]:
            html_out = os.path.join(
                config.OUTPUT_DIR,
                f"mapa_{nombre.lower()}_{tipo_dia}.html"
            )
            plot_flow_map(
                df_od=df,
                gdf=gdf,
                cod_capital=cod_capital,
                nombre_capital=nombre,
                top_n=15,
                output_html=html_out,
                title=f"Flujos hacia {nombre} — {tipo_dia.capitalize()} ({df['fecha'].iloc[0]})",
            )

    print("\n✅  Mapas generados. Ábrelos en el navegador.")


if __name__ == "__main__":
    main()
