from __future__ import annotations

import base64

import streamlit as st

from utils.db import list_flyers

st.set_page_config(page_title="Tilbudsaviser", layout="wide")

st.markdown(
    """
    <style>
        .block-container { padding-top: 2rem; max-width: 1100px; }
        .flyer-card {
            border: 1px solid #e2e2e2;
            border-radius: 6px;
            padding: 1rem 1.25rem;
            margin-bottom: 0.75rem;
            background-color: #fafafa;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Tilbudsaviser")
st.caption("Bla i tilbudsaviser fra butikkene. Prisene i handlekurven er hentet fra disse.")

flyers = list_flyers(only_processed=True)

if not flyers:
    st.info("Ingen tilbudsaviser er publisert ennå.")
else:
    chain_names = sorted({f["stores"]["chain"] or f["stores"]["name"] for f in flyers})
    selected_chain = st.selectbox("Filtrer på kjede", ["Alle"] + chain_names)

    filtered = [
        f for f in flyers
        if selected_chain == "Alle" or (f["stores"]["chain"] or f["stores"]["name"]) == selected_chain
    ]

    for flyer in filtered:
        with st.container():
            st.markdown(
                f"""
                <div class="flyer-card">
                    <strong>{flyer['stores']['name']}</strong> - {flyer['title'] or 'Tilbudsavis'}<br/>
                    <span style="color:#6b6b6b; font-size:0.9rem;">
                        Gyldig {flyer['valid_from']} til {flyer['valid_to']}
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander("Vis avis"):
                st.link_button("Åpne PDF i ny fane", flyer["pdf_url"])
                # Enkel inline-forhåndsvisning der nettleseren støtter det.
                st.markdown(
                    f'<iframe src="{flyer["pdf_url"]}" width="100%" height="700" '
                    f'style="border:1px solid #e2e2e2;"></iframe>',
                    unsafe_allow_html=True,
                )
