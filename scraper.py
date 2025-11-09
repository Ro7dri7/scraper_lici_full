# scraper.py

import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import pandas as pd
from urllib.parse import urljoin
from datetime import datetime
import re
from utils import parse_fecha_seace, fecha_en_rango, extraer_tipo, extraer_departamento
from config import SEACE_URL, DEPARTAMENTOS_PERU


async def scrape_seace_playwright(fecha_inicio: str, fecha_fin: str, max_cards: int):
    print(f"🚀 Iniciando extracción ({fecha_inicio} → {fecha_fin}, máx. {max_cards})...")
    todas_licitaciones = []
    page_count = 1
    max_paginas = 50

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-gpu"])
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()
        try:
            await page.goto(SEACE_URL, timeout=60000)
            await page.wait_for_timeout(6000)

            # 100 por página
            try:
                select = await page.query_selector("mat-select[aria-labelledby*='mat-paginator-page-size-label']")
                if select:
                    await select.click()
                    opt = await page.query_selector("mat-option:has-text('100')")
                    if opt:
                        await opt.click()
                    await page.wait_for_timeout(5000)
            except Exception:
                pass

            while page_count <= max_paginas and len(todas_licitaciones) < max_cards:
                print(f"\n📄 === PÁGINA {page_count} ===")
                cards = await page.query_selector_all("div.bg-fondo-section.rounded-md.p-5.ng-star-inserted")
                if not cards:
                    break

                en_rango_pag = 0
                for card in cards:
                    if len(todas_licitaciones) >= max_cards:
                        break
                    try:
                        html = await card.inner_html()
                        soup = BeautifulSoup(html, "html.parser")
                        p_tags = soup.select("p")

                        codigo = p_tags[0].get_text(strip=True) if len(p_tags) > 0 else "No disponible"
                        entidad = p_tags[1].get_text(strip=True) if len(p_tags) > 1 else "No disponible"
                        desc = p_tags[2].get_text(strip=True) if len(p_tags) > 2 else "No disponible"

                        fecha_pub = "No disponible"
                        for p in p_tags:
                            if p.get_text(strip=True).startswith("Fecha de publicación:"):
                                fecha_pub = p.get_text(strip=True)
                                break

                        if fecha_pub == "No disponible":
                            continue

                        if not fecha_en_rango(fecha_pub, fecha_inicio, fecha_fin):
                            continue

                        enlace = "No disponible"
                        link = soup.select_one("a[href*='/buscador-publico/contrataciones/']")
                        if link and link.get("href"):
                            enlace = urljoin(SEACE_URL, link["href"])

                        lic = {
                            "Código": codigo,
                            "Entidad": entidad,
                            "Servicio": desc,
                            "Tipo": extraer_tipo(desc),
                            "Departamento": extraer_departamento(entidad),
                            "Fecha Publicación": fecha_pub.replace("Fecha de publicación:", "").strip(),
                            "Enlace": enlace
                        }
                        todas_licitaciones.append(lic)
                        en_rango_pag += 1
                    except Exception:
                        continue

                print(f"   ✅ En rango: {en_rango_pag} | Total: {len(todas_licitaciones)}")
                if len(todas_licitaciones) >= max_cards:
                    break

                next_btn = await page.query_selector("button.mat-mdc-paginator-navigation-next")
                if not next_btn or await next_btn.is_disabled():
                    break
                await next_btn.click()
                await page.wait_for_timeout(3000)
                page_count += 1

            # === RESUMEN ===
            print(f"\n{'='*60}")
            print(f"✅ EXTRACCIÓN COMPLETADA")
            print(f"{'='*60}")
            print(f"📊 Total extraídas: {len(todas_licitaciones)}")
            print(f"📄 Páginas procesadas: {page_count - 1}")

            if todas_licitaciones:
                df_temp = pd.DataFrame(todas_licitaciones)
                print(f"\n📈 Por TIPO:")
                for t, c in df_temp["Tipo"].value_counts().items():
                    print(f"   • {t:12} : {c}")
                print(f"\n📍 Por DEPARTAMENTO (Top 10):")
                for d, c in df_temp["Departamento"].value_counts().head(10).items():
                    print(f"   • {d:20} : {c}")
            print(f"{'='*60}\n")
            return todas_licitaciones

        finally:
            # Cierre seguro: ignora errores si ya está cerrado
            try:
                await context.close()
            except Exception:
                pass
            try:
                await browser.close()
            except Exception:
                pass


async def extraer_cubso_batch(urls_codigos):
    total = len(urls_codigos)
    print(f"\n🔍 Iniciando extracción de CUBSO para {total} licitaciones...\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-gpu"])
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()
        try:
            resultados = []
            for idx, (codigo, url) in enumerate(urls_codigos, 1):
                print(f"🔍 [{idx}/{total}] Extrayendo CUBSO de {codigo}...", end=" ")
                if url == "No disponible":
                    cubso = "No disponible"
                else:
                    try:
                        await page.goto(url, timeout=20000)
                        await page.wait_for_timeout(1500)
                        content = await page.content()
                        soup = BeautifulSoup(content, "html.parser")
                        for cell in soup.find_all("td", class_=re.compile(r".*codCubso.*", re.I)):
                            txt = cell.get_text(strip=True)
                            if txt.isdigit() and 13 <= len(txt) <= 16:
                                cubso = txt
                                break
                        else:
                            match = re.search(r"\b\d{13,16}\b", soup.get_text())
                            cubso = match.group() if match else "No encontrado"
                    except Exception:
                        cubso = "Error"
                print(f"✓ {cubso}")
                resultados.append({"Código": codigo, "CUBSO": cubso})
                await asyncio.sleep(0.8)
            return resultados

        finally:
            # Cierre seguro para la función de CUBSO también
            try:
                await context.close()
            except Exception:
                pass
            try:
                await browser.close()
            except Exception:
                pass