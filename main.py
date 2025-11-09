# main.py

import asyncio
import pandas as pd
from scraper import scrape_seace_playwright, extraer_cubso_batch
from utils import extraer_tipo, extraer_departamento
from config import DEPARTAMENTOS_PERU

def solicitar_parametros():
    """Solicita los parámetros al usuario."""
    print("=== 🏛️ SEACE Scraper ===")
    fi = input("📅 Desde (dd/mm/yyyy): ").strip()
    ff = input("📅 Hasta (dd/mm/yyyy): ").strip()
    try:
        max_cards = int(input("🔢 Máximo de licitaciones (100-2000): "))
        if not (100 <= max_cards <= 2000):
            raise ValueError
    except ValueError:
        print("❌ Valor inválido para 'Máx. Lic.'")
        return None, None, None
    return fi, ff, max_cards

def aplicar_filtros(df_global):
    """Aplica filtros avanzados al DataFrame."""
    kw = input("🔍 Keyword (opcional): ").strip()
    tipo = input("🎯 Tipo (Todos/Bien/Servicio/Obra/Consultoría): ").strip()
    depto = input("📍 Departamento (Todos o nombre): ").strip()

    df_f = df_global.copy()

    if kw:
        k = kw.lower()
        df_f = df_f[
            df_f["Código"].str.lower().str.contains(k, na=False) |
            df_f["Entidad"].str.lower().str.contains(k, na=False) |
            df_f["Servicio"].str.lower().str.contains(k, na=False)
        ]

    if tipo != "Todos":
        df_f = df_f[df_f["Tipo"] == tipo]

    if depto != "Todos":
        df_f = df_f[df_f["Departamento"] == depto]

    return df_f

async def main():
    """Función principal que orquesta todo el proceso."""
    fi, ff, max_cards = solicitar_parametros()
    if not fi or not ff or not max_cards:
        return

    # Paso 1: Extraer licitaciones
    print("\n📥 Extrayendo licitaciones...")
    resultados = await scrape_seace_playwright(fi, ff, max_cards)
    if not resultados:
        print("❌ No se encontraron licitaciones")
        return

    df_global = pd.DataFrame(resultados)
    df_global["Fecha Publicación"] = pd.to_datetime(
        df_global["Fecha Publicación"], format="%d/%m/%Y %H:%M:%S", errors="coerce"
    )
    df_global = df_global.sort_values("Fecha Publicación", ascending=False).reset_index(drop=True)
    df_global["Fecha Publicación"] = df_global["Fecha Publicación"].dt.strftime("%d/%m/%Y %H:%M:%S")

    print(f"\n✅ Se extrajeron {len(df_global)} licitaciones.")

    # Mostrar resumen
    print("\n📊 Resumen inicial:")
    print(df_global.head())

    # Paso 2: Filtros y extracción de CUBSO
    print("\n🔍 Aplicando filtros y extrayendo CUBSO...")
    df_filtrado = aplicar_filtros(df_global)
    if df_filtrado.empty:
        print("❌ Sin resultados después de filtrar")
        return

    print(f"✅ {len(df_filtrado)} licitaciones filtradas. Extrayendo CUBSO...")

    urls = [(r["Código"], r["Enlace"]) for _, r in df_filtrado.iterrows() if r["Enlace"] != "No disponible"]
    if not urls:
        print("⚠️ No hay enlaces válidos para extraer CUBSO")
        return

    cubso_data = await extraer_cubso_batch(urls)
    df_cubso = pd.DataFrame(cubso_data)
    df_final = df_filtrado.merge(df_cubso, on="Código", how="left")
    df_final["CUBSO"] = df_final["CUBSO"].fillna("No extraído")

    # Guardar resultado
    output_file = "data/output.csv"
    df_final.to_csv(output_file, index=False, encoding="utf-8")
    print(f"\n💾 Resultado guardado en {output_file}")

    # Mostrar tabla final
    print(f"\n📈 Resultado final ({len(df_final)} registros):")
    print(df_final[["Código", "Entidad", "Tipo", "Departamento", "CUBSO", "Servicio", "Fecha Publicación"]])

if __name__ == "__main__":
    asyncio.run(main())