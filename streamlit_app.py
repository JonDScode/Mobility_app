"""
streamlit_app.py — Dashboard interactivo de Movilidad Sevilla & Málaga
═══════════════════════════════════════════════════════════════════════
Ejecutar con:
    streamlit run streamlit_app.py
"""

from __future__ import annotations

import os
import math
import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import geopandas as gpd
import folium
from folium.plugins import MiniMap, Fullscreen
import streamlit as st
from streamlit_folium import st_folium
import plotly.express as px
import plotly.graph_objects as go

import config

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURACIÓN PÁGINA
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Movilidad Sevilla & Málaga",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# ESTILOS CSS
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #1e3c72, #2a5298);
        border-radius: 12px;
        padding: 18px 22px;
        color: white;
        text-align: center;
        margin-bottom: 8px;
    }
    .metric-card h2 { font-size: 2rem; margin: 0; font-weight: 700; }
    .metric-card p  { font-size: 0.85rem; margin: 4px 0 0; opacity: 0.85; }

    .dormitorio-card {
        background: #fff3cd;
        border-left: 4px solid #ffc107;
        border-radius: 8px;
        padding: 10px 14px;
        margin: 4px 0;
        font-size: 0.9rem;
    }

    .section-header {
        font-size: 1.3rem;
        font-weight: 700;
        color: #1e3c72;
        border-bottom: 2px solid #2a5298;
        padding-bottom: 6px;
        margin: 16px 0 12px;
    }

    div[data-testid="stMetricValue"] { font-size: 2rem !important; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# CARGA DE DATOS (con caché)
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner="📦 Cargando datos OD…")
def cargar_datos_od() -> tuple[pd.DataFrame, pd.DataFrame]:
    ruta_lab = os.path.join(config.OUTPUT_DIR, "od_laborable.parquet")
    ruta_fes = os.path.join(config.OUTPUT_DIR, "od_festivo.parquet")
    if not os.path.exists(ruta_lab):
        return pd.DataFrame(), pd.DataFrame()
    df_lab = pd.read_parquet(ruta_lab)
    df_fes = pd.read_parquet(ruta_fes)
    return df_lab, df_fes


@st.cache_data(show_spinner="🗺️ Cargando geometrías municipales…")
def cargar_geodatos() -> gpd.GeoDataFrame:
    cache = os.path.join(config.OUTPUT_DIR, "municipios_andalucia.parquet")
    if os.path.exists(cache):
        return gpd.read_parquet(cache)
    return gpd.GeoDataFrame()


@st.cache_data(show_spinner="📊 Procesando flujos…")
def calcular_flujos(df_lab_json: str, df_fes_json: str) -> pd.DataFrame:
    """Construye el DataFrame unificado laborable+festivo."""
    df_lab = pd.read_json(df_lab_json, orient="split")
    df_fes = pd.read_json(df_fes_json, orient="split")
    frames = []
    for tipo, df in [("Laborable", df_lab), ("Festivo", df_fes)]:
        tmp = df.rename(columns={
            "id_origin": "Origen",
            "id_destination": "Destino",
            "n_trips": "Viajes",
            "km_total": "Km_total",
        }).copy()
        tmp["Tipo_Dia"] = tipo
        frames.append(tmp)
    return pd.concat(frames, ignore_index=True)


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS ANÁLISIS
# ─────────────────────────────────────────────────────────────────────────────
def viajes_hacia_capital(df: pd.DataFrame, cod_capital: str) -> pd.DataFrame:
    return (
        df[df["id_destination"] == cod_capital]
        .query("id_origin != @cod_capital")
        .sort_values("n_trips", ascending=False)
        .copy()
    )


def detectar_pueblos_dormitorio(df: pd.DataFrame, cod_capital: str,
                                 umbral: float, prefijo: str) -> pd.DataFrame:
    total_sal = df.groupby("id_origin")["n_trips"].sum().rename("total")
    a_cap = (
        df[df["id_destination"] == cod_capital]
        .groupby("id_origin")["n_trips"].sum()
        .rename("a_capital")
    )
    combo = pd.concat([total_sal, a_cap], axis=1).dropna()
    combo["pct"] = combo["a_capital"] / combo["total"]
    dormitorios = combo[combo["pct"] >= umbral]
    if prefijo:
        dormitorios = dormitorios[
            dormitorios.index.astype(str).str.startswith(prefijo)
        ]
    return dormitorios.sort_values("pct", ascending=False).reset_index().rename(
        columns={"id_origin": "Municipio"}
    )


def _centroide_gdf(gdf: gpd.GeoDataFrame) -> pd.DataFrame:
    """Devuelve DataFrame con columnas [cod_ine, lat, lon] y nombre si existe."""
    # Detectar columna INE
    posibles = ["cod_mun", "cod_ine", "codine", "CODINE", "COD_INE",
                "municipio", "id", "ID", "CMUN", "CUMUN", "codigo"]
    col_ine = next((c for c in posibles if c in gdf.columns), None)

    posibles_nom = ["nombre", "municipio", "NMUN", "NOM_MUN", "nom_mun",
                    "NOM", "name", "NAME"]
    col_nom = next((c for c in posibles_nom if c in gdf.columns), None)

    if col_ine is None:
        return pd.DataFrame(columns=["cod_ine", "lat", "lon"])

    gdf2 = gdf.copy()
    gdf2[col_ine] = gdf2[col_ine].astype(str).str.strip()

    if "lat" in gdf2.columns and "lon" in gdf2.columns:
        pts_lat = gdf2["lat"]
        pts_lon = gdf2["lon"]
    else:
        pts_4326 = gdf2.to_crs("EPSG:3857").geometry.centroid.to_crs("EPSG:4326")
        pts_lat = pts_4326.y
        pts_lon = pts_4326.x

    result = pd.DataFrame({
        "cod_ine": gdf2[col_ine].values,
        "lat": pts_lat.values,
        "lon": pts_lon.values,
    })
    if col_nom:
        result["nombre"] = gdf2[col_nom].values
    return result


# ─────────────────────────────────────────────────────────────────────────────
# MAPA FOLIUM
# ─────────────────────────────────────────────────────────────────────────────
def crear_mapa_flujos(
    df_od: pd.DataFrame,
    centroids: pd.DataFrame,
    cod_capital: str,
    nombre_capital: str,
    top_n: int = 15,
    title: str = "Flujos de movilidad",
    mostrar_poligonos: bool = False,
    gdf: gpd.GeoDataFrame | None = None,
) -> folium.Map:
    lat_cap_row = centroids[centroids["cod_ine"] == cod_capital]
    if lat_cap_row.empty:
        st.warning(f"No se encontraron coordenadas para {nombre_capital} ({cod_capital})")
        return folium.Map(location=[37.5, -5.0], zoom_start=8, tiles="CartoDB positron")

    lat_cap = lat_cap_row.iloc[0]["lat"]
    lon_cap = lat_cap_row.iloc[0]["lon"]

    flujos = (
        df_od[df_od["id_destination"] == cod_capital]
        .query("id_origin != @cod_capital")
        .sort_values("n_trips", ascending=False)
        .head(top_n)
    )

    mapa = folium.Map(
        location=[lat_cap, lon_cap],
        zoom_start=9,
        tiles="CartoDB positron",
    )
    MiniMap(toggle_display=True).add_to(mapa)
    Fullscreen().add_to(mapa)

    # Título flotante
    title_html = f"""
    <div style="position:fixed;top:12px;left:50%;transform:translateX(-50%);
                z-index:9999;background:rgba(255,255,255,0.93);padding:7px 18px;
                border-radius:10px;box-shadow:2px 3px 8px rgba(0,0,0,.25);
                font-family:sans-serif;font-size:14px;font-weight:600;
                color:#1e3c72;">
        {title}
    </div>"""
    mapa.get_root().html.add_child(folium.Element(title_html))

    # Capa de polígonos municipales (opcional)
    if mostrar_poligonos and gdf is not None and not gdf.empty:
        folium.GeoJson(
            gdf.__geo_interface__,
            style_function=lambda _: {
                "fillColor": "#cce5ff", "color": "#aaa",
                "weight": 0.5, "fillOpacity": 0.2,
            },
            name="Municipios",
        ).add_to(mapa)

    if flujos.empty:
        st.info("No hay flujos disponibles para los filtros seleccionados.")
        return mapa

    max_trips = flujos["n_trips"].max()
    cent_idx = centroids.set_index("cod_ine")

    for _, row in flujos.iterrows():
        orig = str(row["id_origin"])
        if orig not in cent_idx.index:
            continue
        lat_o = cent_idx.loc[orig, "lat"]
        lon_o = cent_idx.loc[orig, "lon"]
        nombre_orig = cent_idx.loc[orig, "nombre"] if "nombre" in cent_idx.columns else orig

        ratio = row["n_trips"] / max_trips
        peso = 1 + 7 * ratio
        opacidad = 0.4 + 0.5 * ratio

        # Línea de flujo
        folium.PolyLine(
            locations=[[lat_o, lon_o], [lat_cap, lon_cap]],
            weight=peso, color="#E05A2B", opacity=opacidad,
            tooltip=(
                f"<b>{nombre_orig}</b> → {nombre_capital}<br>"
                f"Viajes: <b>{row['n_trips']:,.0f}</b>"
            ),
        ).add_to(mapa)

        # Marcador origen
        folium.CircleMarker(
            location=[lat_o, lon_o],
            radius=5 + 7 * ratio,
            color="#2B7BE0", fill=True, fill_color="#2B7BE0",
            fill_opacity=0.75,
            tooltip=f"<b>{nombre_orig}</b> ({orig})<br>Viajes: {row['n_trips']:,.0f}",
        ).add_to(mapa)

    # Marcador capital
    folium.Marker(
        location=[lat_cap, lon_cap],
        tooltip=f"<b>Capital: {nombre_capital}</b>",
        icon=folium.Icon(color="red", icon="star", prefix="fa"),
    ).add_to(mapa)

    return mapa


# ─────────────────────────────────────────────────────────────────────────────
# GRÁFICOS PLOTLY
# ─────────────────────────────────────────────────────────────────────────────
def grafico_top_origenes(df_lab: pd.DataFrame, df_fes: pd.DataFrame,
                          cod_capital: str, nombre_capital: str,
                          top_n: int, nombres: dict) -> go.Figure:
    r_lab = viajes_hacia_capital(df_lab, cod_capital).head(top_n).copy()
    r_fes = viajes_hacia_capital(df_fes, cod_capital).head(top_n).copy()

    r_lab["nombre"] = r_lab["id_origin"].map(lambda x: nombres.get(str(x), str(x)))
    r_fes["nombre"] = r_fes["id_origin"].map(lambda x: nombres.get(str(x), str(x)))
    r_lab["Tipo"] = "Laborable"
    r_fes["Tipo"] = "Festivo"

    df_plot = pd.concat([r_lab, r_fes], ignore_index=True)

    fig = px.bar(
        df_plot, x="nombre", y="n_trips", color="Tipo",
        barmode="group",
        color_discrete_map={"Laborable": "#2a5298", "Festivo": "#e05a2b"},
        labels={"n_trips": "Viajes", "nombre": "Municipio"},
        title=f"Top {top_n} orígenes hacia {nombre_capital}",
    )
    fig.update_layout(
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="sans-serif"),
        title_font_size=15,
        legend_title_text="Tipo de día",
        xaxis_tickangle=-30,
    )
    return fig


def grafico_comparativa_total(df_lab: pd.DataFrame, df_fes: pd.DataFrame,
                               capitales: dict) -> go.Figure:
    registros = []
    for nombre, cod in capitales.items():
        lab = viajes_hacia_capital(df_lab, cod)["n_trips"].sum()
        fes = viajes_hacia_capital(df_fes, cod)["n_trips"].sum()
        registros.append({"Capital": nombre, "Laborable": lab, "Festivo": fes})

    df = pd.DataFrame(registros).melt(
        id_vars="Capital", var_name="Tipo", value_name="Viajes"
    )
    fig = px.bar(
        df, x="Capital", y="Viajes", color="Tipo",
        barmode="group",
        color_discrete_map={"Laborable": "#2a5298", "Festivo": "#e05a2b"},
        title="Viajes totales recibidos por capital",
    )
    fig.update_layout(
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="sans-serif"), title_font_size=15,
    )
    return fig


def grafico_pueblos_dormitorio(dormitorios: pd.DataFrame,
                                nombre_capital: str, nombres: dict) -> go.Figure:
    if dormitorios.empty:
        return go.Figure().update_layout(
            title="No se detectaron pueblos dormitorio con el umbral actual"
        )
    df = dormitorios.copy()
    df["nombre"] = df["Municipio"].map(lambda x: nombres.get(str(x), str(x)))
    df["pct_pct"] = (df["pct"] * 100).round(1)

    fig = px.bar(
        df.head(20), x="nombre", y="pct_pct",
        color="pct_pct",
        color_continuous_scale="RdYlGn_r",
        labels={"pct_pct": "% viajes a capital", "nombre": "Municipio"},
        title=f"Pueblos dormitorio → {nombre_capital}",
        text="pct_pct",
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    fig.update_layout(
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="sans-serif"), title_font_size=15,
        coloraxis_showscale=False,
        xaxis_tickangle=-35,
    )
    return fig


def grafico_dispersion_viajes(df_lab: pd.DataFrame, df_fes: pd.DataFrame,
                               cod_capital: str, nombre_capital: str,
                               top_n: int, nombres: dict) -> go.Figure:
    r_lab = viajes_hacia_capital(df_lab, cod_capital).head(top_n).copy()
    r_fes = viajes_hacia_capital(df_fes, cod_capital).head(top_n).copy()

    merged = pd.merge(
        r_lab[["id_origin", "n_trips"]].rename(columns={"n_trips": "lab"}),
        r_fes[["id_origin", "n_trips"]].rename(columns={"n_trips": "fes"}),
        on="id_origin", how="outer"
    ).fillna(0)
    merged["nombre"] = merged["id_origin"].map(
        lambda x: nombres.get(str(x), str(x))
    )
    merged["diferencia"] = merged["fes"] - merged["lab"]
    merged["color"] = merged["diferencia"].apply(
        lambda d: "Sube en festivo" if d > 0 else "Baja en festivo"
    )

    fig = px.scatter(
        merged, x="lab", y="fes", text="nombre",
        color="color",
        color_discrete_map={
            "Sube en festivo": "#e05a2b",
            "Baja en festivo": "#2a5298",
        },
        labels={"lab": "Viajes laborable", "fes": "Viajes festivo"},
        title=f"Laborable vs Festivo — {nombre_capital}",
        hover_data={"nombre": True, "lab": ":,.0f", "fes": ":,.0f"},
    )
    max_val = max(merged["lab"].max(), merged["fes"].max()) * 1.05
    fig.add_shape(
        type="line", x0=0, y0=0, x1=max_val, y1=max_val,
        line=dict(dash="dot", color="gray", width=1),
    )
    fig.update_traces(textposition="top center", marker_size=9)
    fig.update_layout(
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="sans-serif"), title_font_size=15,
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# APP PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────
def main():
    # ── CABECERA ──────────────────────────────────────────────────────────────
    st.markdown(
        "<h1 style='text-align:center;color:#1e3c72;'>🗺️ Movilidad Sevilla & Málaga</h1>"
        "<p style='text-align:center;color:#555;font-size:1rem;'>"
        "Análisis de flujos pendulares · Datos MITMA · Junta de Andalucía</p>"
        "<hr style='border:1px solid #e0e0e0;margin-bottom:20px;'>",
        unsafe_allow_html=True,
    )

    # ── CARGAR DATOS ──────────────────────────────────────────────────────────
    df_lab, df_fes = cargar_datos_od()
    gdf = cargar_geodatos()

    datos_ok = not df_lab.empty and not df_fes.empty

    if not datos_ok:
        st.error(
            "⚠️ No se encontraron los datos OD. "
            "Ejecuta primero el pipeline completo con `python app.py`."
        )
        with st.expander("ℹ️ Instrucciones para generar los datos"):
            st.code("python app.py", language="bash")
            st.markdown(
                "El script descargará los datos MITMA y generará los archivos "
                "necesarios en la carpeta `data/`."
            )
        return

    # Centroides para el mapa
    centroids = _centroide_gdf(gdf) if not gdf.empty else pd.DataFrame(
        columns=["cod_ine", "lat", "lon"]
    )
    nombres = dict(zip(centroids["cod_ine"], centroids.get("nombre", centroids["cod_ine"]))) \
        if not centroids.empty else {}

    # ── SIDEBAR ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("## ⚙️ Controles")

        provincia = st.selectbox(
            "Provincia",
            options=list(config.CAPITALES.keys()),
            index=0,
        )
        cod_capital = config.CAPITALES[provincia]
        prefijo_prov = config.PROVINCIAS[provincia]

        tipo_dia = st.radio(
            "Tipo de día",
            options=["Laborable", "Festivo", "Comparativa"],
            index=0,
        )

        top_n = st.slider("Top N municipios en mapa y ranking", 5, 30, 15)

        umbral = st.slider(
            "Umbral pueblo dormitorio (%)",
            min_value=50, max_value=100,
            value=int(config.UMBRAL_PENDULARIDAD * 100),
            step=5,
        ) / 100.0

        mostrar_poligonos = st.toggle("Mostrar polígonos municipales", value=False)

        st.markdown("---")
        st.markdown(
            "📅 **Laborable:** "  + config.FECHA_LABORABLE +
            "  \n🎉 **Festivo:** " + config.FECHA_FESTIVO
        )
        st.markdown("---")
        st.markdown(
            "**Fuentes de datos:**  \n"
            "• [MITMA — datos abiertos](https://www.transportes.gob.es/ministerio/proyectos-singulares/estudios-de-movilidad-con-big-data/opendata-movilidad)  \n"
            "• [DERA — Junta de Andalucía](https://www.juntadeandalucia.es/datosabiertos)"
        )

    # ── DATOS SEGÚN SELECCIÓN ─────────────────────────────────────────────────
    df_sel = df_lab if tipo_dia == "Laborable" else df_fes

    # ── MÉTRICAS RESUMEN ──────────────────────────────────────────────────────
    flujos_hacia = (
        df_sel[df_sel["id_destination"] == cod_capital]
        .query("id_origin != @cod_capital")
    )
    total_viajes = flujos_hacia["n_trips"].sum()
    num_origenes = flujos_hacia["id_origin"].nunique()
    km_med = (flujos_hacia["km_total"] / flujos_hacia["n_trips"]).mean() \
        if "km_total" in flujos_hacia.columns else 0

    dormitorios = detectar_pueblos_dormitorio(df_sel, cod_capital, umbral, prefijo_prov)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("📍 Capital analizada", provincia)
    col2.metric(
        "🚗 Viajes recibidos",
        f"{total_viajes:,.0f}",
        delta=f"{tipo_dia}",
    )
    col3.metric("🏘️ Municipios de origen", f"{num_origenes}")
    col4.metric(
        "🌙 Pueblos dormitorio",
        f"{len(dormitorios)}",
        delta=f"≥{umbral:.0%} hacia {provincia}",
        delta_color="off",
    )

    st.markdown("---")

    # ── TABS PRINCIPALES ──────────────────────────────────────────────────────
    tab_mapa, tab_ranking, tab_dormitorios, tab_comparativa, tab_datos = st.tabs([
        "🗺️ Mapa de flujos",
        "📊 Ranking orígenes",
        "🌙 Pueblos dormitorio",
        "📈 Comparativa Laborable/Festivo",
        "📋 Datos en bruto",
    ])

    # ════════════════════════════════════════════════════════════════════════
    # TAB 1 — MAPA DE FLUJOS
    # ════════════════════════════════════════════════════════════════════════
    with tab_mapa:
        st.markdown(
            f"<div class='section-header'>Flujos hacia {provincia} — "
            f"{'Laborable' if tipo_dia != 'Festivo' else 'Festivo'}"
            "</div>",
            unsafe_allow_html=True,
        )

        if tipo_dia == "Comparativa":
            col_lab_m, col_fes_m = st.columns(2)
            with col_lab_m:
                st.markdown("**📅 Laborable**")
                if not centroids.empty:
                    m_lab = crear_mapa_flujos(
                        df_lab, centroids, cod_capital, provincia,
                        top_n=top_n,
                        title=f"{provincia} · Laborable",
                        mostrar_poligonos=mostrar_poligonos,
                        gdf=gdf if not gdf.empty else None,
                    )
                    st_folium(m_lab, width=None, height=450, returned_objects=[])
                else:
                    st.info("Geometrías no disponibles. Ejecuta el pipeline completo.")
            with col_fes_m:
                st.markdown("**🎉 Festivo**")
                if not centroids.empty:
                    m_fes = crear_mapa_flujos(
                        df_fes, centroids, cod_capital, provincia,
                        top_n=top_n,
                        title=f"{provincia} · Festivo",
                        mostrar_poligonos=mostrar_poligonos,
                        gdf=gdf if not gdf.empty else None,
                    )
                    st_folium(m_fes, width=None, height=450, returned_objects=[])
                else:
                    st.info("Geometrías no disponibles. Ejecuta el pipeline completo.")
        else:
            if not centroids.empty:
                df_map = df_lab if tipo_dia == "Laborable" else df_fes
                fecha_str = config.FECHA_LABORABLE if tipo_dia == "Laborable" else config.FECHA_FESTIVO
                mapa = crear_mapa_flujos(
                    df_map, centroids, cod_capital, provincia,
                    top_n=top_n,
                    title=f"Flujos hacia {provincia} · {tipo_dia} ({fecha_str})",
                    mostrar_poligonos=mostrar_poligonos,
                    gdf=gdf if not gdf.empty else None,
                )
                st_folium(mapa, width=None, height=520, returned_objects=[])
            else:
                st.info(
                    "No se encontraron geometrías municipales. "
                    "Ejecuta `python app.py` para descargarlas."
                )

        with st.expander("ℹ️ Cómo leer el mapa"):
            st.markdown(
                "- **Líneas naranjas**: flujos desde municipios de origen hacia la capital.  \n"
                "  El grosor es proporcional al número de viajes.  \n"
                "- **Puntos azules**: municipios de origen.  \n"
                "  El tamaño es proporcional al número de viajes.  \n"
                "- **Estrella roja**: capital de destino.  \n"
                "- Pasa el cursor sobre líneas o puntos para ver los detalles."
            )

    # ════════════════════════════════════════════════════════════════════════
    # TAB 2 — RANKING DE ORÍGENES
    # ════════════════════════════════════════════════════════════════════════
    with tab_ranking:
        st.markdown(
            f"<div class='section-header'>Top {top_n} municipios que más viajan hacia {provincia}</div>",
            unsafe_allow_html=True,
        )

        if tipo_dia == "Comparativa":
            fig_rank = grafico_top_origenes(df_lab, df_fes, cod_capital, provincia, top_n, nombres)
            st.plotly_chart(fig_rank, use_container_width=True)
        else:
            df_rank = viajes_hacia_capital(df_sel, cod_capital).head(top_n).copy()
            df_rank["nombre"] = df_rank["id_origin"].map(
                lambda x: nombres.get(str(x), str(x))
            )

            fig = px.bar(
                df_rank, x="nombre", y="n_trips",
                color="n_trips",
                color_continuous_scale="Blues",
                labels={"n_trips": "Viajes", "nombre": "Municipio"},
                title=f"Top {top_n} orígenes hacia {provincia} ({tipo_dia})",
                text="n_trips",
            )
            fig.update_traces(
                texttemplate="%{text:,.0f}", textposition="outside"
            )
            fig.update_layout(
                plot_bgcolor="white", paper_bgcolor="white",
                coloraxis_showscale=False,
                font=dict(family="sans-serif"),
                xaxis_tickangle=-30,
            )
            st.plotly_chart(fig, use_container_width=True)

            # Tabla de detalle
            st.dataframe(
                df_rank[["id_origin", "nombre", "n_trips"]].rename(columns={
                    "id_origin": "Código INE",
                    "nombre": "Municipio",
                    "n_trips": "Viajes",
                }),
                use_container_width=True,
                hide_index=True,
            )

    # ════════════════════════════════════════════════════════════════════════
    # TAB 3 — PUEBLOS DORMITORIO
    # ════════════════════════════════════════════════════════════════════════
    with tab_dormitorios:
        st.markdown(
            f"<div class='section-header'>"
            f"🌙 Pueblos dormitorio de {provincia} "
            f"(umbral: ≥{umbral:.0%} de viajes hacia la capital)"
            "</div>",
            unsafe_allow_html=True,
        )

        if dormitorios.empty:
            st.info(
                f"No se detectaron pueblos dormitorio con el umbral actual ({umbral:.0%}).  \n"
                "Prueba a bajar el umbral en el panel lateral."
            )
        else:
            st.success(
                f"Se detectaron **{len(dormitorios)} municipios** donde el "
                f"{umbral:.0%} o más de sus viajes se dirigen a {provincia}."
            )

            # Gráfico
            dormitorios["nombre"] = dormitorios["Municipio"].map(
                lambda x: nombres.get(str(x), str(x))
            )
            fig_dorm = grafico_pueblos_dormitorio(dormitorios, provincia, nombres)
            st.plotly_chart(fig_dorm, use_container_width=True)

            # Tarjetas
            st.markdown("**Detalle de municipios:**")
            cols = st.columns(min(3, len(dormitorios)))
            for i, row in dormitorios.head(9).iterrows():
                nom = nombres.get(str(row["Municipio"]), str(row["Municipio"]))
                col_idx = i % 3
                with cols[col_idx]:
                    st.markdown(
                        f"<div class='dormitorio-card'>"
                        f"<b>{nom}</b> ({row['Municipio']})<br>"
                        f"🏘️ {row['pct']:.1%} de viajes a {provincia}<br>"
                        f"Viajes a capital: {row.get('a_capital', '—'):,.0f}"
                        "</div>",
                        unsafe_allow_html=True,
                    )

            # Tabla completa
            with st.expander("Ver tabla completa"):
                dormitorios["nombre"] = dormitorios["Municipio"].map(
                    lambda x: nombres.get(str(x), str(x))
                )
                st.dataframe(
                    dormitorios.rename(columns={
                        "Municipio": "Código INE",
                        "total": "Total viajes salientes",
                        "a_capital": "Viajes a capital",
                        "pct": "% a capital",
                        "nombre": "Nombre municipio",
                    }),
                    use_container_width=True,
                    hide_index=True,
                )

        st.markdown("---")
        with st.expander("ℹ️ ¿Qué es un pueblo dormitorio?"):
            st.markdown(
                "Un **pueblo dormitorio** es un municipio donde una gran parte "
                "de su población activa trabaja en la capital de provincia.  \n\n"
                "En este análisis, se considera pueblo dormitorio todo municipio "
                f"donde **≥ {umbral:.0%}** de sus viajes registrados tienen como "
                "destino la capital (Sevilla o Málaga).  \n\n"
                "Puedes ajustar el umbral en el panel lateral."
            )

    # ════════════════════════════════════════════════════════════════════════
    # TAB 4 — COMPARATIVA LABORABLE / FESTIVO
    # ════════════════════════════════════════════════════════════════════════
    with tab_comparativa:
        st.markdown(
            "<div class='section-header'>Comparativa entre día laborable y festivo</div>",
            unsafe_allow_html=True,
        )

        col_a, col_b = st.columns(2)

        with col_a:
            fig_total = grafico_comparativa_total(df_lab, df_fes, config.CAPITALES)
            st.plotly_chart(fig_total, use_container_width=True)

        with col_b:
            fig_scatter = grafico_dispersion_viajes(
                df_lab, df_fes, cod_capital, provincia, top_n, nombres
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

        st.markdown("---")

        # Tabla de cambios en el ranking
        st.markdown(f"#### 🔄 Cambios en el Top {top_n} de {provincia}")
        r_lab = set(viajes_hacia_capital(df_lab, cod_capital).head(top_n)["id_origin"].tolist())
        r_fes = set(viajes_hacia_capital(df_fes, cod_capital).head(top_n)["id_origin"].tolist())

        entran = r_fes - r_lab
        salen  = r_lab - r_fes
        estables = r_lab & r_fes

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**✅ Se mantienen en el top**")
            for cod in sorted(estables):
                st.markdown(f"- {nombres.get(cod, cod)} ({cod})")
        with c2:
            st.markdown("**⬆️ Entran en festivo**")
            if entran:
                for cod in sorted(entran):
                    st.markdown(f"- {nombres.get(cod, cod)} ({cod})")
            else:
                st.markdown("_Sin cambios_")
        with c3:
            st.markdown("**⬇️ Salen en festivo**")
            if salen:
                for cod in sorted(salen):
                    st.markdown(f"- {nombres.get(cod, cod)} ({cod})")
            else:
                st.markdown("_Sin cambios_")

    # ════════════════════════════════════════════════════════════════════════
    # TAB 5 — DATOS EN BRUTO
    # ════════════════════════════════════════════════════════════════════════
    with tab_datos:
        st.markdown(
            "<div class='section-header'>Datos en bruto</div>",
            unsafe_allow_html=True,
        )

        vista = st.radio(
            "Dataset",
            ["Laborable", "Festivo"],
            horizontal=True,
        )
        df_view = df_lab if vista == "Laborable" else df_fes

        # Filtrar por provincia seleccionada
        mask = (
            df_view["id_origin"].astype(str).str.startswith(prefijo_prov) |
            df_view["id_destination"].astype(str).str.startswith(prefijo_prov)
        )
        df_view_prov = df_view[mask].copy()

        st.caption(
            f"Mostrando {len(df_view_prov):,} registros de la provincia de {provincia}."
        )
        st.dataframe(df_view_prov.head(500), use_container_width=True, hide_index=True)

        # Descarga CSV
        csv_bytes = df_view_prov.to_csv(index=False).encode("utf-8")
        st.download_button(
            label=f"⬇️ Descargar CSV ({vista.lower()}, {provincia})",
            data=csv_bytes,
            file_name=f"flujos_{provincia.lower()}_{vista.lower()}.csv",
            mime="text/csv",
        )

    # ── FOOTER ────────────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown(
        "<p style='text-align:center;color:#aaa;font-size:0.8rem;'>"
        "Datos MITMA · Junta de Andalucía (DERA) · "
        "Proyecto de análisis de movilidad pendular · "
        f"Fechas: laborable {config.FECHA_LABORABLE} | festivo {config.FECHA_FESTIVO}"
        "</p>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
