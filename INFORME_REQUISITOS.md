# 📋 Informe de Requisitos — Proyecto de Movilidad Sevilla & Málaga

> **Data Analyst · Andalucía · P1 · 2025-2026**  
> Salesianos Social — Don Bosco  
> Fecha: febrero 2026

---

## 1. Descripción general del sistema

El proyecto es una **plataforma de análisis de movilidad** entre municipios de las provincias de Sevilla y Málaga. Combina datos abiertos del Ministerio de Transportes (MITMA) con cartografía oficial de la Junta de Andalucía (DERA/IECA) para identificar flujos de desplazamiento diario, detectar pueblos dormitorio y comparar el comportamiento de la movilidad en días laborables frente a festivos.

El sistema está compuesto por:
- Un **pipeline de datos** en Python (descarga → análisis → exportación).
- Un **dashboard interactivo** en Streamlit accesible desde el navegador.
- Una **mini-librería reutilizable** (`03_mapa_flujos.py`) para generar mapas en cualquier proyecto.

---

## 2. Requisitos implementados ✅

### 2.1 Requisitos del Administrador

| # | Requisito | Cómo se implementa |
|---|-----------|-------------------|
| A1 | Configurar fechas y provincias sin tocar el código | `config.py` centraliza todos los parámetros |
| A2 | Ejecutar el pipeline completo con un solo comando | `python app.py` orquesta los 3 pasos en orden |
| A3 | Descargar datos MITMA automáticamente | `01_descargar_datos.py` vía `pyspainmobility` |
| A4 | Filtrar datos por provincia (Sevilla / Málaga) | Filtro por prefijo INE (`41`, `29`) en `01_descargar_datos.py` |
| A5 | Almacenar datos procesados en formato eficiente | Parquet (`od_laborable.parquet`, `od_festivo.parquet`) |
| A6 | Descargar cartografía municipal automáticamente | `03_mapa_flujos.py` con 3 fuentes y fallback automático (WFS → GPKG → centroides) |
| A7 | Cachear geometrías para evitar descargas repetidas | `municipios_andalucia.parquet` como caché local |
| A8 | Gestionar dependencias del entorno | `requirements.txt` con versiones mínimas |
| A9 | Lanzar el dashboard con un solo comando | `streamlit run streamlit_app.py` |
| A10 | Exportar datos para herramientas externas | `flujos_looker_studio.csv` compatible con Looker Studio, Power BI, etc. |
| A11 | Ajustar el umbral de "pueblo dormitorio" | Variable `UMBRAL_PENDULARIDAD` en `config.py` |
| A12 | Ajustar el Top N del análisis | Variable `TOP_N` en `config.py` |

### 2.2 Requisitos del Usuario (dashboard Streamlit)

| # | Requisito | Pestaña / Control |
|---|-----------|-------------------|
| U1 | Seleccionar la provincia a analizar | Sidebar → desplegable Provincia |
| U2 | Elegir entre día laborable, festivo o comparativa | Sidebar → radio Tipo de día |
| U3 | Ajustar cuántos municipios aparecen en rankings y mapa | Sidebar → slider Top N |
| U4 | Ajustar el umbral de pueblo dormitorio | Sidebar → slider % umbral |
| U5 | Ver un mapa interactivo de flujos con flechas proporcionales | Pestaña 🗺️ Mapa de flujos |
| U6 | Comparar mapas laborable y festivo lado a lado | Pestaña 🗺️ → modo Comparativa |
| U7 | Activar/desactivar polígonos municipales en el mapa | Sidebar → toggle polígonos |
| U8 | Ver el ranking de municipios que más viajan a la capital | Pestaña 📊 Ranking orígenes |
| U9 | Identificar pueblos dormitorio con gráfico y tarjetas | Pestaña 🌙 Pueblos dormitorio |
| U10 | Comparar volumen de viajes laborable vs festivo | Pestaña 📈 Comparativa |
| U11 | Ver qué municipios entran/salen del ranking en festivo | Pestaña 📈 → tabla de cambios |
| U12 | Consultar los datos en bruto con filtro por provincia | Pestaña 📋 Datos en bruto |
| U13 | Descargar los datos filtrados en CSV | Pestaña 📋 → botón descarga |
| U14 | Ver métricas resumen de un vistazo | KPIs en cabecera (viajes, orígenes, dormitorios) |
| U15 | Acceder a las fuentes de datos originales | Sidebar → enlaces MITMA y DERA |

---

## 3. Requisitos NO implementados — Oportunidades de mejora 🔭

### 3.1 Con datos ya disponibles en el proyecto

| # | Requisito | Descripción |
|---|-----------|-------------|
| P1 | Análisis de distancia media por municipio | Calcular y mostrar el km medio de desplazamiento por origen en el dashboard |
| P2 | Evolución temporal (varios días / meses) | Ampliar el pipeline para descargar un rango de fechas y mostrar tendencias |
| P3 | Mapa de calor (heatmap) de origen de viajes | Añadir capa de heatmap en Folium sobre el mapa de flujos actual |
| P4 | Alertas de cambio de patrón | Notificación automática cuando un municipio cambia su destino principal entre laborable y festivo |
| P5 | Comparativa entre provincias en el mismo gráfico | Mostrar Sevilla y Málaga simultáneamente en el gráfico de dispersión |
| P6 | Exportar el mapa como imagen PNG | Botón de captura del mapa Folium para presentaciones |

### 3.2 Con datos abiertos de otras agencias españolas

---

#### 🏫 Ministerio de Educación y FP
**Fuente:** [estadisticas.educacion.gob.es](https://estadisticas.educacion.gob.es)  
**Datos disponibles:** Centros educativos geolocalizados (colegios, institutos, universidades) por municipio.

| # | Requisito potencial |
|---|---------------------|
| E1 | Superponer en el mapa la ubicación de centros educativos para correlacionar flujos con presencia de colegios/universidades |
| E2 | Identificar municipios con alta movilidad hacia capitales que también tienen déficit de centros educativos propios |
| E3 | Análisis de "municipios satélite educativos": origen de estudiantes vs destino del centro |

---

#### 🏥 Ministerio de Sanidad — SNS
**Fuente:** [datos.gob.es — Centros sanitarios](https://datos.gob.es/es/catalogo/e05070101-centros-sanitarios)  
**Datos disponibles:** Hospitales, centros de salud y consultorios por municipio y provincia.

| # | Requisito potencial |
|---|---------------------|
| S1 | Detectar municipios dormitorio con escasa cobertura sanitaria propia (dependencia sanitaria + laboral) |
| S2 | Mapa de accesibilidad: tiempo de desplazamiento estimado desde municipios a hospitales de referencia |
| S3 | Correlación entre ratio camas/habitante y volumen de desplazamientos hacia capitales |

---

#### 🏛️ INE — Instituto Nacional de Estadística
**Fuente:** [ine.es — Padrón municipal, Censo, Estadística de migraciones](https://www.ine.es)  
**Datos disponibles:** Población por municipio y tramo de edad, movimientos migratorios interprovinciales, renta media por hogar.

| # | Requisito potencial |
|---|---------------------|
| I1 | Normalizar los flujos por población (viajes per cápita) para comparar municipios de distinto tamaño |
| I2 | Correlación entre renta media del municipio y distancia media de desplazamiento |
| I3 | Identificar municipios con decrecimiento poblacional y alta pendularidad (riesgo de despoblamiento) |
| I4 | Pirámide de edad de los municipios dormitorio vs municipios de destino |

---

#### 🚌 Consorcio de Transportes de Andalucía / Junta de Andalucía
**Fuente:** [juntadeandalucia.es/datosabiertos](https://www.juntadeandalucia.es/datosabiertos)  
**Datos disponibles:** Líneas de autobús interurbano, paradas, frecuencias, GTFS de transporte público.

| # | Requisito potencial |
|---|---------------------|
| T1 | Superposición de flujos de movilidad privada con rutas de transporte público existentes |
| T2 | Detectar flujos de alta demanda no cubiertos por transporte público (oportunidades de nuevas líneas) |
| T3 | Mapa comparativo: municipios con buena/mala conexión de bus según su pendularidad |

---

#### 🌿 Ministerio para la Transición Ecológica (MITECO)
**Fuente:** [datos.gob.es — emisiones CO₂](https://datos.gob.es/es/catalogo/e00003901)  
**Datos disponibles:** Factores de emisión por tipo de vehículo y km recorridos.

| # | Requisito potencial |
|---|---------------------|
| C1 | Calcular la huella de carbono estimada de los flujos pendulares (n_trips × km × factor emisión) |
| C2 | Ranking de municipios con mayor impacto ambiental por movilidad diaria |
| C3 | Comparativa de emisiones laborable vs festivo |

---

#### 🎨 Ministerio de Cultura — Patrimonio y Museos
**Fuente:** [datos.gob.es — Museos y bienes culturales](https://datos.gob.es/es/catalogo/e00003801)  
**Datos disponibles:** Museos, monumentos, bienes de interés cultural geolocalizados.

| # | Requisito potencial |
|---|---------------------|
| Cu1 | Correlacionar flujos festivos con municipios de alta concentración de patrimonio cultural (turismo cultural) |
| Cu2 | Mapa de destinos festivos enriquecido con puntos de interés cultural y museos |

---

#### 🏠 Ministerio de Vivienda
**Fuente:** [datos.gob.es — Precio de la vivienda](https://datos.gob.es/es/catalogo/e05068001)  
**Datos disponibles:** Precio medio €/m² por municipio y trimestre.

| # | Requisito potencial |
|---|---------------------|
| V1 | Correlación entre precio de la vivienda y pendularidad: ¿los municipios dormitorio tienen vivienda más barata? |
| V2 | Mapa burbuja: precio vivienda vs viajes a capital por municipio |

---

## 4. Resumen de cobertura

```
┌─────────────────────────────────────────────┬──────────┬────────────┐
│ Área                                        │ Impl. ✅ │ Pendiente 🔭│
├─────────────────────────────────────────────┼──────────┼────────────┤
│ Pipeline de datos (descarga y procesado)    │    12    │     2      │
│ Visualización dashboard (usuario final)     │    15    │     4      │
│ Enriquecimiento con educación               │     0    │     3      │
│ Enriquecimiento con sanidad                 │     0    │     3      │
│ Enriquecimiento con datos INE               │     0    │     4      │
│ Enriquecimiento con transporte público      │     0    │     3      │
│ Enriquecimiento con medio ambiente          │     0    │     3      │
│ Enriquecimiento con cultura y patrimonio    │     0    │     2      │
│ Enriquecimiento con vivienda                │     0    │     2      │
├─────────────────────────────────────────────┼──────────┼────────────┤
│ TOTAL                                       │    27    │    26      │
└─────────────────────────────────────────────┴──────────┴────────────┘
```

---

## 5. Stack tecnológico actual

| Componente | Tecnología |
|-----------|-----------|
| Lenguaje | Python 3.13 |
| Datos de movilidad | pyspainmobility ≥ 1.1.1 |
| Datos geográficos | geopandas, shapely, fiona |
| Cartografía | WFS IECA / GPKG DERA (Junta de Andalucía) |
| Mapas interactivos | Folium + streamlit-folium |
| Gráficos | Plotly Express |
| Dashboard | Streamlit ≥ 1.35 |
| Almacenamiento | Apache Parquet (pyarrow) + CSV |
| Entorno | Python venv |

---

## 6. Fuentes de datos abiertas de referencia

| Fuente | URL | Licencia |
|--------|-----|---------|
| MITMA — Movilidad | https://www.transportes.gob.es/ministerio/proyectos-singulares/estudios-de-movilidad-con-big-data | Abierta |
| DERA — Junta de Andalucía | https://www.juntadeandalucia.es/datosabiertos | CC BY 4.0 |
| IECA — WFS Municipios | https://www.juntadeandalucia.es/institutodeestadisticaycartografia | CC BY 4.0 |
| INE — Padrón y Censo | https://www.ine.es/dyngs/INEbase | Reutilización libre |
| datos.gob.es (portal nacional) | https://datos.gob.es | Varía por dataset |
| Ministerio de Educación | https://estadisticas.educacion.gob.es | Abierta |
| Ministerio de Sanidad | https://datos.gob.es/es/catalogo/e05070101 | Abierta |
| Consorcio Transportes And. | https://www.juntadeandalucia.es/datosabiertos | CC BY 4.0 |

---

*Informe generado automáticamente a partir del análisis del código fuente del proyecto.*
