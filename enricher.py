#!/usr/bin/env python3
"""
City Spending Enricher
Reads expenses.csv -> enriches via APIs -> outputs enriched.json
"""

import csv
import json
import requests
from datetime import datetime, timezone
from pathlib import Path

INPUT_FILE = "expenses.csv"
OUTPUT_FILE = "enriched.json"
TIMEOUT = 10  # seconds


def geocode(city, country_code):
    url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&country={country_code}&count=1"
    r = requests.get(url, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    if "results" not in data or not data["results"]:
        return None, None
    res = data["results"][0]
    return res.get("latitude"), res.get("longitude")


def current_weather(lat, lon):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
    r = requests.get(url, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    cw = data.get("current_weather", {})
    return cw.get("temperature"), cw.get("windspeed")


def convert_fx(local_currency, amount):
    url = f"https://api.exchangerate.host/convert?from={local_currency}&to=USD&amount={amount}"
    r = requests.get(url, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()

    # Some responses may not have "info"
    fx_rate = None
    amount_usd = None

    if "info" in data and "rate" in data["info"]:
        fx_rate = data["info"]["rate"]

    if "result" in data:
        amount_usd = data["result"]

    return fx_rate, amount_usd



def main():
    enriched = []
    input_path = Path(INPUT_FILE)

    with input_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            city = row["city"].strip()
            cc = row["country_code"].strip()
            local_currency = row["local_currency"].strip()
            amount_local = float(row["amount"])

            # Step 1: geocode
            lat, lon = geocode(city, cc)
            if lat is None or lon is None:
                print(f"⚠️ Could not geocode {city}, {cc}")
                continue

            # Step 2: weather
            temp_c, wind_mps = current_weather(lat, lon)

            # Step 3: FX conversion
            fx_rate, amount_usd = convert_fx(local_currency, amount_local)

            # Timestamp
            retrieved_at = datetime.now(timezone.utc).isoformat()

            enriched.append({
                "city": city,
                "country_code": cc,
                "local_currency": local_currency,
                "amount_local": amount_local,
                "fx_rate_to_usd": round(fx_rate, 4) if fx_rate else None,
                "amount_usd": round(amount_usd, 2) if amount_usd else None,
                "latitude": lat,
                "longitude": lon,
                "temperature_c": temp_c,
                "wind_speed_mps": wind_mps,
                "retrieved_at": retrieved_at,
            })

    # Write JSON
    with open(OUTPUT_FILE, "w", encoding="utf-8") as out:
        json.dump(enriched, out, indent=2, ensure_ascii=False)

    print(f"✅ Enriched data written to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
