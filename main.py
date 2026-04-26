import os
import json
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
from anthropic import Anthropic

app = FastAPI(title="AdGenius - Agente Copy")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

REGLAS_CANAL = {
    "Facebook": "max 150 palabras, llamado a la acción claro, tono cercano",
    "Instagram": "max 100 palabras + exactamente 5 hashtags relevantes al final",
    "WhatsApp": "max 80 palabras, conversacional y directo, como mensaje entre amigos",
    "TikTok": "max 80 palabras, gancho impactante desde la primera línea, energético",
    "Email": "incluye 'Asunto: ...' en la primera línea, luego el cuerpo, max 120 palabras",
    "Cartel": "max 40 palabras, headline grande y potente para impresión física",
}

class NegocioInput(BaseModel):
    nombre: str
    rubro: str
    producto: str
    publico: str = "público general"
    oferta: str = ""
    tono: str = "amigable"
    canales: List[str] = ["Facebook", "Instagram"]

class AnuncioOutput(BaseModel):
    canal: str
    texto: str

class CopyResponse(BaseModel):
    anuncios: List[AnuncioOutput]
    negocio: str
    tono: str

@app.get("/")
def health():
    return {"status": "ok", "agente": "adgenius-copy"}

@app.post("/generar", response_model=CopyResponse)
async def generar_copy(data: NegocioInput):
    canales_validos = [c for c in data.canales if c in REGLAS_CANAL]
    if not canales_validos:
        raise HTTPException(status_code=400, detail="Ningún canal válido. Usa: Facebook, Instagram, WhatsApp, TikTok, Email, Cartel")

    reglas = "\n".join([f"- {c}: {REGLAS_CANAL[c]}" for c in canales_validos])

    prompt = f"""Eres un experto en marketing y publicidad para micro y pequeñas empresas (MYPES) de Perú.
Tu trabajo es crear anuncios publicitarios efectivos, concisos y listos para usar en el idioma español peruano natural.

DATOS DEL NEGOCIO:
- Nombre: {data.nombre}
- Rubro: {data.rubro}
- Producto/Servicio: {data.producto}
- Público objetivo: {data.publico}
- Oferta/Promoción: {data.oferta if data.oferta else "ninguna especial"}
- Tono deseado: {data.tono}
- Canales: {", ".join(canales_validos)}

REGLAS POR CANAL:
{reglas}

INSTRUCCIONES:
1. Genera un anuncio DIFERENTE y OPTIMIZADO para cada canal listado
2. Adapta el lenguaje al tono: {data.tono}
3. Usa español peruano natural, cercano, sin anglicismos innecesarios
4. Si hay oferta, inclúyela de forma llamativa
5. Cada anuncio debe sentirse escrito por un humano, no por una IA

Responde ÚNICAMENTE con JSON válido sin backticks ni texto adicional:
{{"anuncios": [{{"canal": "nombre del canal", "texto": "texto del anuncio"}}]}}"""

    try:
        respuesta = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = respuesta.content[0].text.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(raw)
        anuncios = [AnuncioOutput(**a) for a in parsed.get("anuncios", [])]

        return CopyResponse(
            anuncios=anuncios,
            negocio=data.nombre,
            tono=data.tono
        )
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"Error al parsear respuesta de IA: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error interno: {str(e)}")
