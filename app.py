"""
app.py — Punto de entrada principal
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Ejecuta el pipeline completo en orden:
  1. Descarga de datos OD (pyspainmobility)
  2. Análisis de pendularidad y pueblos dormitorio
  3. Generación de mapas interactivos (folium)
"""

import importlib.util
import os


def run_module(filename: str):
    path = os.path.join(os.path.dirname(__file__), filename)
    spec = importlib.util.spec_from_file_location(filename, path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    print("=" * 60)
    print("  🚀  PIPELINE MOVILIDAD SEVILLA & MÁLAGA")
    print("=" * 60)

    print("\n[1/3] Descargando datos de movilidad …")
    run_module("01_descargar_datos.py").main()

    print("\n[2/3] Ejecutando análisis de pendularidad …")
    run_module("02_analisis_pendularidad.py").main()

    print("\n[3/3] Generando mapas interactivos …")
    run_module("03_mapa_flujos.py").main()

    print("\n" + "=" * 60)
    print("  ✅  Pipeline completado.")
    print("  📂  Revisa la carpeta ./data/ para los resultados.")
    print("=" * 60)


if __name__ == "__main__":
    main()