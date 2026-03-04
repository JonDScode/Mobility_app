# 🗺️ Análisis de Flujos y Pueblos Dormitorio — Sevilla & Málaga

Proyecto educativo de análisis de movilidad urbana con datos abiertos del MITMA,
visualizado mediante un **dashboard interactivo en Streamlit**.

## 📁 Estructura del proyecto

```
demo_mobility/
│
├── config.py                   # Parámetros globales (fechas, provincias, umbrales)
├── app.py                      # Pipeline completo de datos (ejecutar primero)
├── streamlit_app.py            # 🆕 Dashboard interactivo Streamlit
│
├── 01_descargar_datos.py       # Descarga OD vía pyspainmobility → ./data/
├── 02_analisis_pendularidad.py # Análisis: top municipios, pueblos dormitorio
├── 03_mapa_flujos.py           # Mapas interactivos con Folium
│
├── requirements.txt
└── data/                       # Generado automáticamente por app.py
    ├── od_laborable.parquet
    ├── od_festivo.parquet
    ├── flujos_looker_studio.csv
    ├── municipios_andalucia.parquet  (caché geometrías)
    ├── mapa_sevilla_laborable.html
    ├── mapa_sevilla_festivo.html
    ├── mapa_málaga_laborable.html
    └── mapa_málaga_festivo.html
```

## 🚀 Ejecución

### 1. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 2. Generar los datos (una sola vez, ~2-5 min)
```bash
python app.py
```
Esto descarga los datos MITMA, genera los parquets OD y los mapas HTML estáticos.

### 3. Lanzar el dashboard interactivo
```bash
streamlit run streamlit_app.py
```
El dashboard se abrirá automáticamente en `http://localhost:8501`.

### Ejecutar el pipeline paso a paso (opcional)
```bash
python 01_descargar_datos.py      # Descarga datos MITMA
python 02_analisis_pendularidad.py # Análisis en consola
python 03_mapa_flujos.py          # Genera mapas HTML estáticos
```

## 🖥️ Dashboard Streamlit

El dashboard `streamlit_app.py` ofrece 5 pestañas interactivas:

| Pestaña | Descripción |
|---------|-------------|
| 🗺️ **Mapa de flujos** | Mapa Folium con flechas proporcionales al volumen de viajes. Modo comparativa lado a lado (laborable/festivo) |
| 📊 **Ranking orígenes** | Top N municipios que más viajan hacia la capital seleccionada |
| 🌙 **Pueblos dormitorio** | Municipios donde ≥ X% de los viajes van a la capital, con gráfico y tarjetas |
| 📈 **Comparativa** | Gráfico de dispersión laborable vs festivo y cambios en el ranking |
| 📋 **Datos en bruto** | Tabla filtrable con descarga CSV |

### Panel lateral (sidebar)
- Selección de **provincia** (Sevilla / Málaga)
- Tipo de día: **Laborable**, **Festivo** o **Comparativa**
- Slider **Top N** municipios
- Slider **umbral** de pueblo dormitorio (%)
- Toggle para mostrar **polígonos municipales** en el mapa

## 🎯 Reto para los alumnos

> *"Identificad los 3 municipios de Sevilla o Málaga que más personas envían a la capital
> en un día laborable y comparadlo con un festivo (1 de enero). ¿Se mantiene el patrón
> o cambia a zonas de costa/ocio?"*

Usa la pestaña **📈 Comparativa** del dashboard para responder esta pregunta visualmente,
o ejecuta `02_analisis_pendularidad.py` para obtener el resultado en consola.

## ⚙️ Configuración (`config.py`)

Edita `config.py` para cambiar los parámetros del análisis sin tocar el código:

```python
FECHA_LABORABLE   = "2022-01-03"   # Día laborable representativo
FECHA_FESTIVO     = "2022-01-01"   # Festivo nacional (Año Nuevo)
PROVINCIAS        = {"Sevilla": "41", "Málaga": "29"}
CAPITALES         = {"Sevilla": "41091", "Málaga": "29067"}
UMBRAL_PENDULARIDAD = 0.80         # 80% → umbral pueblo dormitorio
TOP_N             = 3              # Top N en análisis de consola
```

## 🔬 Datos utilizados

- **Movilidad**: [MITMA Open Data](https://www.transportes.gob.es/ministerio/proyectos-singulares/estudios-de-movilidad-con-big-data)
  via [pyspainmobility](https://pyspainmobility.github.io/pySpainMobility/)
- **Cartografía**: [DERA — Junta de Andalucía](https://www.juntadeandalucia.es/institutodeestadisticaycartografia)
  (GPKG oficial, licencia CC BY 4.0). Fallback automático a WFS IECA o centroides hardcodeados.

## 📦 Mini-librería open-source (`03_mapa_flujos.py`)

El fichero `03_mapa_flujos.py` contiene la función `plot_flow_map()` importable
como utilidad independiente en cualquier proyecto:

```python
from visualize_flows import plot_flow_map

plot_flow_map(
    df_od,
    gdf_municipios,
    cod_capital="41091",
    nombre_capital="Sevilla",
    output_html="mi_mapa.html"
)
```

## 📊 Exportación a Looker Studio (alternativa)

Si prefieres Looker Studio al dashboard local:

1. Sube `data/flujos_looker_studio.csv` a Google Looker Studio.
2. Usa el gráfico **"Mapa de líneas de flujo"** (Flow Map).
3. Configura:
   - Dimensión origen: `Municipio_Origen`
   - Dimensión destino: `Municipio_Destino`
   - Métrica: `Total_Viajes`
   - Filtro: `Tipo_Dia = laborable` / `festivo`
