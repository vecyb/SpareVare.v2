"""
Gjør om en tilbudsavis (PDF) til en strukturert liste av tilbud,
ved å rendre hver side som et bilde og be Claude lese ut varer/priser.

Dette er et hjelpemiddel for admin, ikke noe kunder trigger selv.
Resultatet skal alltid gjennomgås av en admin før det lagres i databasen
(se pages/2_Admin.py) - modellen kan gjøre feil, spesielt på priser
med ører, "før/nå"-priser og uklare bilder.
"""

from __future__ import annotations

import base64
import json
import re

import fitz  # PyMuPDF
import streamlit as st
from anthropic import Anthropic

MODEL = "claude-sonnet-5"

EXTRACTION_PROMPT = """Du ser på en side fra en norsk dagligvarekjedes tilbudsavis.

Les ut ALLE tilbud/varer som er synlige på siden. For hver vare, returner:
- product_name: varenavnet slik det står i avisen (inkluder merke og størrelse/mengde hvis synlig)
- price: tilbudsprisen som tall (kun tallverdi, bruk punktum som desimaltegn, ikke kr-tegn)
- original_price: normalpris/før-pris HVIS den er synlig (f.eks overstrøket pris). Bruk null hvis ikke synlig.
- unit: mengde/enhet hvis synlig, f.eks "250g", "1L", "6 stk". Bruk null hvis ikke synlig.

Ignorer rene dekor-elementer, logoer og generisk markedsføringstekst som ikke er en konkret vare med pris.
Hvis du ikke er sikker på et tall, gjør ditt beste anslag heller enn å utelate varen.

Svar KUN med et JSON-array, uten noe annen tekst, uten markdown-fences. Eksempel på format:
[
  {"product_name": "Friele Kaffe 250g", "price": 39.9, "original_price": 59.9, "unit": "250g"},
  {"product_name": "Tine Lettmelk 1L", "price": 19.9, "original_price": null, "unit": "1L"}
]
"""


def render_pdf_pages_as_images(pdf_path: str, dpi: int = 200) -> list[bytes]:
    """Rendrer hver side i PDF-en til en PNG (som bytes), uten avhengighet av poppler."""
    doc = fitz.open(pdf_path)
    zoom = dpi / 72
    matrix = fitz.Matrix(zoom, zoom)
    images = []
    for page in doc:
        pix = page.get_pixmap(matrix=matrix)
        images.append(pix.tobytes("png"))
    doc.close()
    return images


def _parse_json_array(text: str) -> list[dict]:
    text = text.strip()
    # Sikkerhetsnett i tilfelle modellen likevel legger på markdown-fences
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def extract_offers_from_page(image_bytes: bytes) -> list[dict]:
    """Sender ett sidebilde til Claude og returnerer en liste av tilbud (rå, uvaliderte)."""
    client = Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])
    b64_image = base64.standard_b64encode(image_bytes).decode("utf-8")

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": b64_image,
                        },
                    },
                    {"type": "text", "text": EXTRACTION_PROMPT},
                ],
            }
        ],
    )

    text_parts = [block.text for block in response.content if block.type == "text"]
    full_text = "\n".join(text_parts)
    return _parse_json_array(full_text)


def extract_offers_from_pdf(pdf_path: str, progress_callback=None) -> list[dict]:
    """
    Kjører hele PDF-en gjennom uttrekket, side for side.
    progress_callback(current_page, total_pages) kan brukes til å vise fremdrift i UI.
    """
    images = render_pdf_pages_as_images(pdf_path)
    all_offers: list[dict] = []
    for i, image_bytes in enumerate(images, start=1):
        page_offers = extract_offers_from_page(image_bytes)
        all_offers.extend(page_offers)
        if progress_callback:
            progress_callback(i, len(images))
    return all_offers


def suggest_tag_for_product(product_name: str, existing_tags: list[str]) -> str | None:
    """
    Enkel heuristikk: se om et av de eksisterende, kanoniske tag-navnene
    forekommer som delstreng i produktnavnet (case-insensitive).
    Returnerer beste gjetning, eller None hvis ingenting matcher
    (da må admin velge/lage tag manuelt).
    """
    name_lower = product_name.lower()
    matches = [tag for tag in existing_tags if tag.lower() in name_lower]
    if not matches:
        return None
    # Velg lengste match (mest spesifikk), f.eks "Kaffebønner" foran "Kaffe"
    return max(matches, key=len)
