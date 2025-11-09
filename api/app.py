# api/app.py

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import asyncio
from scraper import scrape_seace_playwright, extraer_cubso_batch
import pandas as pd

app = FastAPI(title="SEACE Scraper API")

class ScrapeRequest(BaseModel):
    fecha_inicio: str
    fecha_fin: str
    max_cards: int = 500

class FilterRequest(BaseModel):
    keyword: Optional[str] = None
    tipo: Optional[str] = None
    departamento: Optional[str] = None

@app.post("/scrape/")
async def scrape(request: ScrapeRequest):
    try:
        resultados = await scrape_seace_playwright(request.fecha_inicio, request.fecha_fin, request.max_cards)
        if not resultados:
            raise HTTPException(status_code=404, detail="No se encontraron licitaciones")
        return {"data": resultados}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/filter_and_cubso/")
async def filter_and_cubso(request: FilterRequest):
    # Aquí deberías tener una forma de cargar los datos previamente scrapeados
    # Esto es solo un ejemplo conceptual
    raise HTTPException(status_code=501, detail="Funcionalidad no implementada aún")