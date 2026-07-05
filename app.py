from __future__ import annotations

import streamlit as st

from utils.cart import compute_multi_store_optimum, compute_single_store_totals
from utils.db import get_active_offers_for_tags, search_product_tags

st.set_page_config(page_title="Dagligvare - Handlekurv", layout="wide")

# ---------------------------------------------------------------------------
# Enkel, nøytral styling. Ingen ikoner/emoji - ren tekst og tydelig hierarki.
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
        .block-container { padding-top: 2rem; max-width: 1100px; }
        h1, h2, h3 { font-weight: 600; }
        .cart-row {
            border-bottom: 1px solid #e6e6e6;
            padding: 0.5rem 0;
        }
        .store-card {
            border: 1px solid #e2e2e2;
            border-radius: 6px;
            padding: 1rem 1.25rem;
            margin-bottom: 0.75rem;
            background-color: #fafafa;
        }
        .store-card-total {
            font-size: 1.4rem;
            font-weight: 600;
        }
        .muted {
            color: #6b6b6b;
            font-size: 0.9rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

if "cart" not in st.session_state:
    st.session_state["cart"] = []  # liste av {"tag_id", "tag_name", "quantity"}

st.title("Handlekurv")
st.caption(
    "Søk etter varer og legg dem i kurven. Prisene er hentet fra denne ukens "
    "tilbudsaviser - se siden 'Tilbudsaviser' for å bla i selve avisene."
)

# ---------------------------------------------------------------------------
# Søk og legg til vare
# ---------------------------------------------------------------------------
st.subheader("Legg til vare")

search_col, qty_col = st.columns([4, 1])
with search_col:
    query = st.text_input(
        "Søk", placeholder="Skriv f.eks 'kaff' ...", label_visibility="collapsed"
    )

matches = search_product_tags(query) if query else []

if matches:
    st.write("Velg riktig vare:")
    cols = st.columns(min(len(matches), 4) or 1)
    for i, tag in enumerate(matches):
        with cols[i % len(cols)]:
            if st.button(tag["name"], key=f"add_{tag['id']}", use_container_width=True):
                existing = next(
                    (c for c in st.session_state["cart"] if c["tag_id"] == tag["id"]), None
                )
                if existing:
                    existing["quantity"] += 1
                else:
                    st.session_state["cart"].append(
                        {"tag_id": tag["id"], "tag_name": tag["name"], "quantity": 1}
                    )
                st.rerun()
elif query:
    st.caption("Ingen treff. Prøv et annet søkeord.")

st.divider()

# ---------------------------------------------------------------------------
# Kurvinnhold
# ---------------------------------------------------------------------------
st.subheader("Din handlekurv")

if not st.session_state["cart"]:
    st.caption("Handlekurven er tom.")
else:
    for idx, item in enumerate(st.session_state["cart"]):
        row = st.columns([4, 2, 1])
        with row[0]:
            st.write(item["tag_name"])
        with row[1]:
            new_qty = st.number_input(
                "Antall",
                min_value=1,
                value=item["quantity"],
                key=f"qty_{item['tag_id']}",
                label_visibility="collapsed",
            )
            item["quantity"] = int(new_qty)
        with row[2]:
            if st.button("Fjern", key=f"remove_{item['tag_id']}"):
                st.session_state["cart"].pop(idx)
                st.rerun()

    if st.button("Tøm handlekurv"):
        st.session_state["cart"] = []
        st.rerun()

st.divider()

# ---------------------------------------------------------------------------
# Beregning
# ---------------------------------------------------------------------------
st.subheader("Finn beste pris")
st.caption(
    "Beregningen er basert på varer som faktisk er på tilbud denne perioden. "
    "Varer uten registrert tilbud noe sted vises som ikke funnet."
)

mode = st.radio(
    "Velg strategi",
    ["Billigste butikk totalt", "Billigst kombinert (flere butikker)"],
    horizontal=True,
    label_visibility="collapsed",
)

if st.button("Beregn", type="primary", disabled=not st.session_state["cart"]):
    tag_ids = [item["tag_id"] for item in st.session_state["cart"]]
    offers = get_active_offers_for_tags(tag_ids)

    if not offers:
        st.warning("Fant ingen aktive tilbud for varene i kurven din akkurat nå.")
    elif mode == "Billigste butikk totalt":
        results = compute_single_store_totals(st.session_state["cart"], offers)
        for r in results:
            with st.container():
                st.markdown(
                    f"""
                    <div class="store-card">
                        <div class="store-card-total">{r['store_name']} - {r['total_price']:.2f} kr</div>
                        <div class="muted">{r['num_covered']} av {r['num_total']} varer funnet på tilbud her</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                with st.expander("Detaljer"):
                    for line in r["covered_items"]:
                        st.write(
                            f"{line['tag_name']} x{line['quantity']} - "
                            f"{line['unit_price']:.2f} kr/stk = {line['line_total']:.2f} kr"
                        )
                    if r["missing_items"]:
                        st.caption(
                            "Ikke på tilbud her: " + ", ".join(r["missing_items"])
                        )
    else:
        plan = compute_multi_store_optimum(st.session_state["cart"], offers)
        st.markdown(f"### Samlet: {plan['grand_total']:.2f} kr")
        for store_plan in plan["stores"]:
            with st.container():
                st.markdown(
                    f"""
                    <div class="store-card">
                        <div class="store-card-total">{store_plan['store_name']} - {store_plan['subtotal']:.2f} kr</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                for line in store_plan["items"]:
                    st.write(
                        f"{line['tag_name']} x{line['quantity']} - "
                        f"{line['unit_price']:.2f} kr/stk = {line['line_total']:.2f} kr"
                    )
        if plan["not_found_items"]:
            st.warning(
                "Ingen tilbud funnet for: " + ", ".join(plan["not_found_items"])
            )
