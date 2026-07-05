"""
Database-lag mot Supabase.

Forenklet versjon: én klient, med anon-nøkkelen, som både leser og skriver.
Det finnes ingen innlogging ennå, så RLS-policyene i supabase_schema.sql
er satt opp til å tillate skriving fra alle. Se README.md for hvordan du
strammer inn tilgangen når du legger til innlogging senere.
"""

from __future__ import annotations

import datetime as dt
from functools import lru_cache

import streamlit as st
from supabase import Client, create_client


@lru_cache(maxsize=1)
def get_client() -> Client:
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON_KEY"])


# ---------------------------------------------------------------------------
# Lesing
# ---------------------------------------------------------------------------

def list_stores() -> list[dict]:
    res = get_client().table("stores").select("*").order("name").execute()
    return res.data or []


def list_product_tags() -> list[dict]:
    res = get_client().table("product_tags").select("*").order("name").execute()
    return res.data or []


def search_product_tags(query: str, limit: int = 8) -> list[dict]:
    """Søk i de forhåndsdefinerte tagsene. Case-insensitive 'inneholder'-søk."""
    query = query.strip()
    if not query:
        return []
    res = (
        get_client()
        .table("product_tags")
        .select("*")
        .ilike("name", f"%{query}%")
        .order("name")
        .limit(limit)
        .execute()
    )
    return res.data or []


def list_flyers(only_processed: bool = True) -> list[dict]:
    q = get_client().table("flyers").select("*, stores(name, chain)").order("uploaded_at", desc=True)
    if only_processed:
        q = q.eq("processed", True)
    res = q.execute()
    return res.data or []


def get_active_offers_for_tags(tag_ids: list[int]) -> list[dict]:
    """Henter aktive tilbud (innenfor gyldighetsperiode) for gitte product_tag_id-er."""
    if not tag_ids:
        return []
    today = dt.date.today().isoformat()
    res = (
        get_client()
        .table("offers")
        .select("*, stores(name, chain), product_tags(name)")
        .in_("product_tag_id", tag_ids)
        .lte("valid_from", today)
        .gte("valid_to", today)
        .execute()
    )
    return res.data or []


# ---------------------------------------------------------------------------
# Skriving (brukes av opplastingssiden - ingen tilgangskontroll ennå)
# ---------------------------------------------------------------------------

def create_flyer(store_id: int, title: str, valid_from: dt.date, valid_to: dt.date, pdf_url: str) -> dict:
    res = (
        get_client()
        .table("flyers")
        .insert(
            {
                "store_id": store_id,
                "title": title,
                "valid_from": valid_from.isoformat(),
                "valid_to": valid_to.isoformat(),
                "pdf_url": pdf_url,
                "processed": False,
            }
        )
        .execute()
    )
    return res.data[0]


def mark_flyer_processed(flyer_id: int) -> None:
    get_client().table("flyers").update({"processed": True}).eq("id", flyer_id).execute()


def upload_pdf(local_path: str, storage_path: str) -> str:
    """Laster en PDF opp til Supabase Storage og returnerer offentlig URL."""
    bucket = st.secrets.get("FLYER_BUCKET", "flyers")
    client = get_client()
    with open(local_path, "rb") as f:
        client.storage.from_(bucket).upload(
            storage_path, f, {"content-type": "application/pdf", "upsert": "true"}
        )
    return client.storage.from_(bucket).get_public_url(storage_path)


def insert_offers(rows: list[dict]) -> None:
    """rows: liste av dicts som matcher offers-tabellen."""
    if not rows:
        return
    get_client().table("offers").insert(rows).execute()


def create_product_tag(name: str, category: str | None = None) -> dict:
    res = (
        get_client()
        .table("product_tags")
        .upsert({"name": name, "category": category}, on_conflict="name")
        .execute()
    )
    return res.data[0]
