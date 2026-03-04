"""
Configuración centralizada del proyecto.
Modifica estas variables según tus necesidades.
"""

# ── Fechas del análisis ──────────────────────────────────────────────────────
# Día laborable representativo (lunes)
FECHA_LABORABLE   = "2022-01-03"
# Festivo nacional (Año Nuevo)
FECHA_FESTIVO     = "2022-01-01"

# ── Provincias a analizar ────────────────────────────────────────────────────
# Prefijos INE de las provincias (Sevilla = 41, Málaga = 29)
PROVINCIAS = {
    "Sevilla": "41",
    "Málaga":  "29",
}

# Código INE de las capitales
CAPITALES = {
    "Sevilla": "41091",
    "Málaga":  "29067",
}

# ── Directorio de datos en bruto ─────────────────────────────────────────────
OUTPUT_DIR = "data"

# ── WFS Junta de Andalucía ───────────────────────────────────────────────────
WFS_URL   = "https://www.juntadeandalucia.es/institutodeestadisticaycartografia/geoserver-ieca/wfs"
WFS_LAYER = "v_municipios_and"

# ── Umbral pendularidad (% de viajes salientes para ser "pueblo dormitorio") ─
UMBRAL_PENDULARIDAD = 0.80   # 80 %

# ── Top N municipios en el ranking ───────────────────────────────────────────
TOP_N = 3
