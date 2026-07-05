"""
Ren beregningslogikk for handlekurven. Ingen Streamlit- eller databaseavhengigheter her,
slik at logikken er lett å teste isolert.

MVP-begrensning (viktig å kommunisere til brukeren i UI):
Vi har KUN data om varer som er på tilbud i en aktuell avis. Vi har ikke
ordinærpriser for hele sortimentet. Det betyr:
- "Billigste butikk totalt" ser kun på summen av kurv-varene som faktisk
  er på tilbud i hver butikk - ikke butikkens fulle pris for hele kurven.
- "Billigst kombinert" plukker, for hver vare, butikken med lavest
  tilbudspris - og varer uten noe tilbud noe sted blir markert som sådan.
"""

from __future__ import annotations

from collections import defaultdict


def _offers_by_tag_and_store(offers: list[dict]) -> dict[int, dict[int, dict]]:
    """
    offers: rader fra get_active_offers_for_tags(), som inkluderer nøstet
    stores og product_tags.
    Returnerer: {tag_id: {store_id: billigste_offer_dict}}
    Hvis flere tilbud finnes for samme vare+butikk (f.eks fra ulike aviser),
    beholdes det billigste.
    """
    result: dict[int, dict[int, dict]] = defaultdict(dict)
    for offer in offers:
        tag_id = offer["product_tag_id"]
        store_id = offer["store_id"]
        existing = result[tag_id].get(store_id)
        if existing is None or offer["price"] < existing["price"]:
            result[tag_id][store_id] = offer
    return result


def compute_single_store_totals(cart_items: list[dict], offers: list[dict]) -> list[dict]:
    """
    cart_items: [{"tag_id": int, "tag_name": str, "quantity": int}, ...]
    offers: rader fra get_active_offers_for_tags()

    Returnerer, for hver butikk som har minst ett tilbud relevant for kurven,
    en oppsummering sortert etter (flest dekkede varer, deretter lavest pris).
    """
    by_tag_store = _offers_by_tag_and_store(offers)
    store_names: dict[int, str] = {}
    for offer in offers:
        store_names[offer["store_id"]] = offer["stores"]["name"]

    results = []
    for store_id, store_name in store_names.items():
        covered = []
        total = 0.0
        for item in cart_items:
            offer = by_tag_store.get(item["tag_id"], {}).get(store_id)
            if offer:
                line_total = offer["price"] * item["quantity"]
                total += line_total
                covered.append(
                    {
                        "tag_name": item["tag_name"],
                        "quantity": item["quantity"],
                        "unit_price": offer["price"],
                        "line_total": line_total,
                    }
                )
        missing = [item["tag_name"] for item in cart_items if item["tag_id"] not in
                   {t for t, stores in by_tag_store.items() if store_id in stores}]
        results.append(
            {
                "store_id": store_id,
                "store_name": store_name,
                "num_covered": len(covered),
                "num_total": len(cart_items),
                "total_price": round(total, 2),
                "covered_items": covered,
                "missing_items": missing,
            }
        )

    results.sort(key=lambda r: (-r["num_covered"], r["total_price"]))
    return results


def compute_multi_store_optimum(cart_items: list[dict], offers: list[dict]) -> dict:
    """
    Finner, for hver vare i kurven, butikken med lavest tilbudspris.
    Returnerer en samlet plan gruppert per butikk, samt total pris og
    liste over varer det ikke finnes tilbud på noe sted.
    """
    by_tag_store = _offers_by_tag_and_store(offers)

    plan_by_store: dict[int, dict] = {}
    not_found = []
    grand_total = 0.0

    for item in cart_items:
        store_options = by_tag_store.get(item["tag_id"], {})
        if not store_options:
            not_found.append(item["tag_name"])
            continue

        best_store_id, best_offer = min(store_options.items(), key=lambda kv: kv[1]["price"])
        line_total = best_offer["price"] * item["quantity"]
        grand_total += line_total

        if best_store_id not in plan_by_store:
            plan_by_store[best_store_id] = {
                "store_id": best_store_id,
                "store_name": best_offer["stores"]["name"],
                "items": [],
                "subtotal": 0.0,
            }
        plan_by_store[best_store_id]["items"].append(
            {
                "tag_name": item["tag_name"],
                "quantity": item["quantity"],
                "unit_price": best_offer["price"],
                "line_total": line_total,
            }
        )
        plan_by_store[best_store_id]["subtotal"] += line_total

    for store_plan in plan_by_store.values():
        store_plan["subtotal"] = round(store_plan["subtotal"], 2)

    return {
        "stores": sorted(plan_by_store.values(), key=lambda s: -s["subtotal"]),
        "grand_total": round(grand_total, 2),
        "not_found_items": not_found,
    }
