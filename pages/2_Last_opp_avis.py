from __future__ import annotations

import datetime as dt
import tempfile

import pandas as pd
import streamlit as st

from utils.db import (
    create_flyer,
    create_product_tag,
    insert_offers,
    list_product_tags,
    list_stores,
    mark_flyer_processed,
    upload_pdf,
)
from utils.extraction import extract_offers_from_pdf, suggest_tag_for_product

st.set_page_config(page_title="Last opp avis", layout="wide")

st.title("Last opp tilbudsavis")
st.caption(
    "Ingen innlogging ennå - denne siden er åpen mens vi validerer at opplasting, "
    "tolkning og bruk av tilbudsdataene fungerer godt nok."
)

stores = list_stores()
store_options = {s["name"]: s["id"] for s in stores}

with st.form("upload_flyer"):
    store_name = st.selectbox("Butikk/kjede", list(store_options.keys()))
    title = st.text_input("Tittel (valgfritt)", placeholder="f.eks Kiwi uke 27")
    col1, col2 = st.columns(2)
    with col1:
        valid_from = st.date_input("Gyldig fra", value=dt.date.today())
    with col2:
        valid_to = st.date_input("Gyldig til", value=dt.date.today() + dt.timedelta(days=6))
    pdf_file = st.file_uploader("PDF-fil", type=["pdf"])
    submitted = st.form_submit_button("Last opp og tolk avisen")

if submitted:
    if not pdf_file:
        st.error("Du må velge en PDF-fil.")
    else:
        with st.spinner("Laster opp PDF..."):
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                tmp.write(pdf_file.read())
                tmp_path = tmp.name

            storage_path = f"{store_name}/{dt.datetime.now().isoformat()}_{pdf_file.name}"
            pdf_url = upload_pdf(tmp_path, storage_path)
            flyer = create_flyer(
                store_id=store_options[store_name],
                title=title,
                valid_from=valid_from,
                valid_to=valid_to,
                pdf_url=pdf_url,
            )

        progress_bar = st.progress(0.0, text="Tolker sider med Claude...")

        def on_progress(current, total):
            progress_bar.progress(current / total, text=f"Tolker side {current} av {total}")

        with st.spinner("Trekker ut varer fra avisen..."):
            raw_offers = extract_offers_from_pdf(tmp_path, progress_callback=on_progress)

        if not raw_offers:
            st.warning(
                "Fant ingen varer i avisen. PDF-en er lastet opp, men du må evt. "
                "legge inn varer manuelt eller prøve en annen fil."
            )
        else:
            existing_tags = [t["name"] for t in list_product_tags()]
            for offer in raw_offers:
                offer["suggested_tag"] = suggest_tag_for_product(
                    offer.get("product_name", ""), existing_tags
                ) or ""
                offer.setdefault("original_price", None)
                offer.setdefault("unit", None)

            st.session_state["pending_flyer_id"] = flyer["id"]
            st.session_state["pending_store_id"] = store_options[store_name]
            st.session_state["pending_valid_from"] = valid_from
            st.session_state["pending_valid_to"] = valid_to
            st.session_state["pending_offers"] = raw_offers
            st.success(f"Fant {len(raw_offers)} varer. Se gjennom og godkjenn under.")

st.divider()

# ---------------------------------------------------------------------------
# Gjennomgang og godkjenning av uttrukne varer, før de lagres i offers-tabellen
# ---------------------------------------------------------------------------
if "pending_offers" in st.session_state:
    st.header("Se gjennom uttrukne varer")
    st.caption(
        "Rett opp navn, priser og velg riktig kategori-tag for hver vare før du lagrer. "
        "Rader uten tag opprettes ikke - fyll inn en tag eller la varen stå tom for å hoppe over den."
    )

    existing_tag_names = [t["name"] for t in list_product_tags()]

    df = pd.DataFrame(st.session_state["pending_offers"])
    if "suggested_tag" in df.columns:
        df = df.rename(columns={"suggested_tag": "tag"})

    edited_df = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "product_name": st.column_config.TextColumn("Varenavn"),
            "price": st.column_config.NumberColumn("Pris", format="%.2f"),
            "original_price": st.column_config.NumberColumn("Normalpris", format="%.2f"),
            "unit": st.column_config.TextColumn("Enhet"),
            "tag": st.column_config.TextColumn(
                "Kategori-tag",
                help=f"Eksisterende tags: {', '.join(existing_tag_names)}",
            ),
        },
    )

    if st.button("Lagre godkjente varer", type="primary"):
        rows_to_insert = []
        for _, row in edited_df.iterrows():
            tag_name = str(row.get("tag") or "").strip()
            if not tag_name:
                continue
            tag = create_product_tag(tag_name)
            rows_to_insert.append(
                {
                    "flyer_id": st.session_state["pending_flyer_id"],
                    "store_id": st.session_state["pending_store_id"],
                    "product_tag_id": tag["id"],
                    "product_name_raw": row.get("product_name") or "",
                    "price": float(row.get("price") or 0),
                    "original_price": (
                        float(row["original_price"]) if pd.notna(row.get("original_price")) else None
                    ),
                    "unit": row.get("unit") or None,
                    "valid_from": st.session_state["pending_valid_from"].isoformat(),
                    "valid_to": st.session_state["pending_valid_to"].isoformat(),
                }
            )

        insert_offers(rows_to_insert)
        mark_flyer_processed(st.session_state["pending_flyer_id"])

        for key in ["pending_offers", "pending_flyer_id", "pending_store_id", "pending_valid_from", "pending_valid_to"]:
            del st.session_state[key]

        st.success(f"Lagret {len(rows_to_insert)} varer, og avisen er nå synlig for kunder.")
        st.rerun()
