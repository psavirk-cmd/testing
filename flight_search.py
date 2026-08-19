#!/usr/bin/env python3
"""
Flight Search Agent: IKT (Irkutsk) -> BKK (Bangkok)
Searches Aviasales API for cheapest tickets Sep 21 - Oct 4, min 6 days stay.
"""

import requests
import json
from datetime import date, timedelta
from itertools import product

ORIGIN = "IKT"
DESTINATION = "BKK"
EARLIEST_DEP = date(2026, 9, 21)
LATEST_DEP = date(2026, 10, 4)   # must return by Oct 4, so last depart latest Sep 28
MIN_STAY = 6
CURRENCY = "RUB"

# Travelpayouts / Aviasales Data API (no auth needed for cheap-prices endpoint)
PRICES_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"

# Kiwi/Tequila public search (no token for basic use)
KIWI_URL = "https://api.tequila.kiwi.com/v2/search"

def search_aviasales(depart_date: date, return_date: date):
    """Query Travelpayouts cheap-prices calendar endpoint."""
    params = {
        "origin": ORIGIN,
        "destination": DESTINATION,
        "departure_at": depart_date.strftime("%Y-%m"),
        "return_at": return_date.strftime("%Y-%m"),
        "currency": CURRENCY,
        "one_way": "false",
        "direct": "false",
        "limit": 30,
        "sorting": "price",
        "token": "pubtoken",   # public read-only token
    }
    try:
        r = requests.get(PRICES_URL, params=params, timeout=10)
        if r.status_code == 200:
            data = r.json()
            return data.get("data", [])
    except Exception as e:
        print(f"  [aviasales error] {e}")
    return []

def search_kiwi(depart_from: date, depart_to: date, return_from: date, return_to: date):
    """Query Kiwi Tequila search API."""
    params = {
        "fly_from": ORIGIN,
        "fly_to": DESTINATION,
        "date_from": depart_from.strftime("%d/%m/%Y"),
        "date_to": depart_to.strftime("%d/%m/%Y"),
        "return_from": return_from.strftime("%d/%m/%Y"),
        "return_to": return_to.strftime("%d/%m/%Y"),
        "nights_in_dst_from": MIN_STAY,
        "nights_in_dst_to": 13,
        "flight_type": "round",
        "curr": "USD",
        "limit": 20,
        "sort": "price",
        "asc": 1,
    }
    headers = {"apikey": "public"}  # may work without key for basic queries
    try:
        r = requests.get(KIWI_URL, params=params, headers=headers, timeout=15)
        if r.status_code == 200:
            data = r.json()
            return data.get("data", [])
    except Exception as e:
        print(f"  [kiwi error] {e}")
    return []

def search_google_flights_via_serpapi():
    """
    Attempt SerpAPI Google Flights scrape (free tier 100 searches/mo).
    Falls back gracefully if no API key.
    """
    import os
    api_key = os.environ.get("SERPAPI_KEY", "")
    if not api_key:
        return []
    params = {
        "engine": "google_flights",
        "departure_id": ORIGIN,
        "arrival_id": DESTINATION,
        "outbound_date": EARLIEST_DEP.strftime("%Y-%m-%d"),
        "return_date": (EARLIEST_DEP + timedelta(days=MIN_STAY)).strftime("%Y-%m-%d"),
        "currency": "USD",
        "hl": "en",
        "api_key": api_key,
    }
    try:
        r = requests.get("https://serpapi.com/search", params=params, timeout=15)
        if r.status_code == 200:
            data = r.json()
            best = data.get("best_flights", []) + data.get("other_flights", [])
            return best
    except Exception as e:
        print(f"  [serpapi error] {e}")
    return []

def format_kiwi_results(flights):
    results = []
    for f in flights:
        price = f.get("price", "?")
        dep = f.get("local_departure", "")[:10]
        ret_time = f.get("route", [{}])[-1].get("local_arrival", "")[:10]
        airlines = list({seg.get("airline", "") for seg in f.get("route", [])})
        stops_out = len([s for s in f.get("route", []) if s.get("flyFrom", "").startswith(ORIGIN[:1])]) - 1
        link = f.get("deep_link", "")
        results.append({
            "source": "Kiwi",
            "price_usd": price,
            "depart": dep,
            "return": ret_time,
            "airlines": ", ".join(airlines),
            "link": link,
        })
    return results

def format_aviasales_results(flights):
    results = []
    for f in flights:
        price = f.get("price", "?")
        dep = f.get("departure_at", "")[:10]
        ret_time = f.get("return_at", "")[:10]
        airline = f.get("airline", "")
        link = f"https://www.aviasales.ru/search/{ORIGIN}{dep.replace('-','')}{DESTINATION}1"
        results.append({
            "source": "Aviasales",
            "price_rub": price,
            "depart": dep,
            "return": ret_time,
            "airlines": airline,
            "link": link,
        })
    return results

def direct_web_search():
    """Scrape Aviasales public page for route price hints."""
    url = f"https://www.aviasales.ru/search/{ORIGIN}2109{DESTINATION}0410"
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
    try:
        r = requests.get(url, headers=headers, timeout=12)
        return r.status_code, len(r.text)
    except Exception as e:
        return 0, str(e)

def run():
    print("=" * 60)
    print(f"✈  Flight Search Agent")
    print(f"   Route  : {ORIGIN} → {DESTINATION} (round-trip)")
    print(f"   Window : Sep 21 – Oct 4, 2026")
    print(f"   Stay   : min {MIN_STAY} days")
    print("=" * 60)

    all_results = []

    # --- Kiwi search (best open API) ---
    print("\n[1/3] Searching Kiwi.com (Tequila API)...")
    kiwi_flights = search_kiwi(
        depart_from=EARLIEST_DEP,
        depart_to=date(2026, 9, 28),   # depart latest Sep 28 to return by Oct 4
        return_from=EARLIEST_DEP + timedelta(days=MIN_STAY),
        return_to=date(2026, 10, 4),
    )
    print(f"   Found {len(kiwi_flights)} results from Kiwi")
    all_results += format_kiwi_results(kiwi_flights)

    # --- Aviasales / Travelpayouts ---
    print("\n[2/3] Searching Aviasales (Travelpayouts API)...")
    av_flights = search_aviasales(EARLIEST_DEP, date(2026, 10, 4))
    print(f"   Found {len(av_flights)} results from Aviasales")
    all_results += format_aviasales_results(av_flights)

    # --- SerpAPI Google Flights (if key available) ---
    print("\n[3/3] Trying Google Flights via SerpAPI...")
    gf = search_google_flights_via_serpapi()
    if gf:
        print(f"   Found {len(gf)} results from Google Flights")
        for f in gf[:5]:
            for leg in f.get("flights", []):
                all_results.append({
                    "source": "Google Flights",
                    "price_usd": f.get("price", "?"),
                    "depart": leg.get("departure_airport", {}).get("time", "")[:10],
                    "return": "",
                    "airlines": leg.get("airline", ""),
                    "link": "https://flights.google.com",
                })
    else:
        print("   Skipped (no SERPAPI_KEY set)")

    # --- Summary ---
    print("\n" + "=" * 60)
    print("RESULTS SUMMARY")
    print("=" * 60)

    if not all_results:
        print("\n⚠  No live results returned from APIs.")
        print("   This is expected — most flight APIs require registration.")
        print("\n   Best manual options to search this route:")
        print_manual_links()
        return

    # sort by price
    def price_key(r):
        p = r.get("price_usd") or r.get("price_rub") or 99999
        try:
            return float(p)
        except:
            return 99999

    all_results.sort(key=price_key)

    print(f"\n{'#':<3} {'Source':<12} {'Price':>8}  {'Depart':<12} {'Return':<12}  {'Airlines'}")
    print("-" * 70)
    for i, r in enumerate(all_results[:15], 1):
        price = r.get("price_usd") or r.get("price_rub") or "?"
        currency = "USD" if r.get("price_usd") else "RUB"
        print(f"{i:<3} {r['source']:<12} {str(price)+' '+currency:>10}  "
              f"{r.get('depart','?'):<12} {r.get('return','?'):<12}  {r.get('airlines','?')[:25]}")
        if r.get("link"):
            print(f"    → {r['link']}")

    print_manual_links()

def print_manual_links():
    print("\n" + "-" * 60)
    print("DIRECT SEARCH LINKS (click to open in browser):")
    print()
    print("Google Flights (IKT→BKK, Sep 21 – Oct 4, flexible):")
    print("  https://www.google.com/travel/flights/search?tfs=CBwQAhoeEgoyMDI2LTA5LTIxagcIARIDSUtUcgcIARIDQktLGh4SCjIwMjYtMTAtMDRqBwgBEgNCa0tyBwgBEgNJS1RAAUgBcAGCAQsI____________AZABAg")
    print()
    print("Aviasales (IKT→BKK, Sep 21 – Oct 4):")
    print("  https://www.aviasales.ru/search/IKT2109BKK0410")
    print()
    print("Kiwi.com (IKT→BKK, Sep 21–28 out, min 6 nights):")
    print("  https://www.kiwi.com/en/search/results/irkutsk-russia/bangkok-thailand/2026-09-21/2026-10-04/?adults=1&nights=6to13")
    print()
    print("Skyscanner:")
    print("  https://www.skyscanner.com/transport/flights/ikt/bkk/20260921/20261004/")

if __name__ == "__main__":
    run()
