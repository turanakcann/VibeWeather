"""Güncel hava durumu: Open-Meteo. Anahtar istemez; verisi CC BY 4.0, ticari olmayan kullanım ücretsizdir."""
import json
import math
import re
from pathlib import Path

import requests
import streamlit as st

from ayarlar import anahtar

HAVA = "https://api.open-meteo.com/v1/forecast"
YER_ARA = "https://geocoding-api.open-meteo.com/v1/search"
YEDEK = "https://api.weatherapi.com/v1/current.json"
# [ad, il, enlem, boylam, nüfus]: 81 il ve ilçeler, Wikidata (CC0)
YERLER = json.loads((Path(__file__).parent / "veri" / "yerler.json").read_text(encoding="utf-8"))

# Dünya Meteoroloji Örgütü kodu -> (gündüz yazısı, ekrandaki sahne)
KODLAR = {
    0: ("Güneşli", "acik"), 1: ("Çoğunlukla güneşli", "acik"), 2: ("Parçalı bulutlu", "bulut"), 3: ("Çok bulutlu", "bulut"),
    45: ("Sisli", "sis"), 48: ("Kırağılı sis", "sis"),
    51: ("Hafif çiseleyen yağmur", "yagmur"), 53: ("Çiseleyen yağmur", "yagmur"), 55: ("Yoğun çiseleyen yağmur", "yagmur"),
    56: ("Dondurucu çiseleme", "yagmur"), 57: ("Dondurucu çiseleme", "yagmur"),
    61: ("Hafif yağmurlu", "yagmur"), 63: ("Yağmurlu", "yagmur"), 65: ("Kuvvetli yağmurlu", "yagmur"),
    66: ("Dondurucu yağmurlu", "yagmur"), 67: ("Dondurucu yağmurlu", "yagmur"),
    71: ("Hafif kar yağışlı", "kar"), 73: ("Kar yağışlı", "kar"), 75: ("Yoğun kar yağışlı", "kar"), 77: ("Kar taneli", "kar"),
    80: ("Hafif sağanak yağmurlu", "yagmur"), 81: ("Sağanak yağmurlu", "yagmur"), 82: ("Şiddetli sağanak yağmurlu", "yagmur"),
    85: ("Hafif kar yağışlı", "kar"), 86: ("Yoğun kar yağışlı", "kar"),
    95: ("Gök gürültülü fırtına", "firtina"), 96: ("Dolulu fırtına", "firtina"), 99: ("Dolulu fırtına", "firtina"),
}


class Hata(Exception):
    """Mesajı kullanıcıya gösterilir."""


def sade(metin):
    """"İZMİR" ile "izmir"i, "Çankırı" ile "cankiri"yi eşitler."""
    return metin.replace("İ", "i").replace("I", "i").lower().translate(str.maketrans("çğıöşüâîû", "cgiosuaiu")).strip()


def yerde_ara(metin):
    """İl ve ilçe listesinden (ad, ülke, enlem, boylam); "Kadıköy, İstanbul" da olur."""
    parcalar = [p for p in re.split(r"[,/\s]+", sade(metin)) if p not in ("", "turkiye", "turkey", "merkez")]
    ad = " ".join(parcalar)
    adaylar = [y for y in YERLER if ad in (sade(y[0]), sade(f"{y[0]} {y[1]}"), sade(f"{y[1]} {y[0]}"))]
    if not adaylar:
        return None
    # İl, aynı adlı ilçeden önce gelir; adı aynı ilçelerde kalabalık olan.
    y = max(adaylar, key=lambda y: (y[0] == y[1], y[4]))
    return (y[0] if y[0] == y[1] else f"{y[0]}, {y[1]}"), "Türkiye", y[2], y[3]


def dunyada_ara(metin):
    sonuc = istek(YER_ARA, {"name": metin.split(",")[0].strip(), "language": "tr", "count": 20}).get("results") or []
    yerler = [y for y in sonuc if y.get("feature_code", "").startswith("PPL")]
    if not yerler:
        raise Hata("Bu yeri bulamadım. İl veya ilçe adı yaz: Çankırı, Kadıköy, Urla.")
    y = max(yerler, key=lambda y: (y.get("population") or 0) * (20 if y.get("country_code") == "TR" else 1))
    # Servis ülkeyi "Türkiye Cumhuriyeti" diye yazıyor.
    return y["name"], "Türkiye" if y.get("country_code") == "TR" else y.get("country") or "", y["latitude"], y["longitude"]


def en_yakin(enlem, boylam):
    """Koordinatın ilçesi. Konum hiçbir adres servisine gönderilmez."""
    def km(y):
        return math.hypot(y[2] - enlem, (y[3] - boylam) * math.cos(math.radians(enlem))) * 111
    y = min(YERLER, key=km)
    return (y[0] if y[0] == y[1] else f"{y[0]}, {y[1]}") if km(y) < 45 else None


def istek(adres, parametreler):
    for deneme in (1, 2):
        try:
            y = requests.get(adres, params=parametreler, timeout=10)
            y.raise_for_status()
            return y.json()
        except (requests.RequestException, ValueError) as e:
            print("Hava servisi hatası:", type(e).__name__, getattr(e.response, "status_code", "") if hasattr(e, "response") else "")
    raise Hata("Hava durumu şu an alınamadı. Bir dakika sonra yeniden dene.")


def yedekten(enlem, boylam):
    """Open-Meteo yanıt vermezse ve WEATHER_API_KEY tanımlıysa WeatherAPI'ye sorulur."""
    s = istek(YEDEK, {"key": anahtar("WEATHER_API_KEY"), "q": f"{enlem},{boylam}", "lang": "tr"})
    h, yazi = s["current"], s["current"]["condition"]["text"]
    sahneler = (("firtina", "fırtına|gök gür"), ("kar", r"\bkar\b|karlı|tipi"), ("yagmur", "yağmur|sağanak|çise"),
                ("sis", "sis|pus"), ("acik", "güneş|açık"))
    return {"derece": h["temp_c"], "hissedilen": h["feelslike_c"], "nem": h["humidity"], "ruzgar": h["wind_kph"], "yazi": yazi,
            "tema": next((t for t, k in sahneler if re.search(k, yazi.lower())), "bulut"), "gunduz": bool(h["is_day"]),
            "dilim": s["location"]["tz_id"]}


def olc(enlem, boylam):
    try:
        s = istek(HAVA, {"latitude": enlem, "longitude": boylam, "timezone": "auto",
                         "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,is_day"})
    except Hata:
        if anahtar("WEATHER_API_KEY"):
            return yedekten(enlem, boylam)
        raise
    h = s["current"]
    yazi, tema = KODLAR.get(h["weather_code"], ("Bulutlu", "bulut"))
    if not h["is_day"]:
        yazi = {"Güneşli": "Açık", "Çoğunlukla güneşli": "Çoğunlukla açık"}.get(yazi, yazi)
    return {"derece": h["temperature_2m"], "hissedilen": h["apparent_temperature"], "nem": h["relative_humidity_2m"],
            "ruzgar": h["wind_speed_10m"], "yazi": yazi, "tema": tema, "gunduz": bool(h["is_day"]), "dilim": s["timezone"]}


@st.cache_data(ttl=600, show_spinner=False)
def _hava(sorgu):
    koordinat = re.fullmatch(r"(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)", sorgu)
    if koordinat:
        # İki ondalık yaklaşık 1 km'dir; hava için yeter, kişinin evini ele vermez.
        enlem, boylam = (round(float(x), 2) for x in koordinat.groups())
        ad, ulke = None, ""
    else:
        ad, ulke, enlem, boylam = yerde_ara(sorgu) or dunyada_ara(sorgu)
    h = olc(enlem, boylam)
    if koordinat:
        # Saat dilimi, sınıra yakın komşu ülkeyi Türk ilçesi sanmayı önler.
        ad = en_yakin(enlem, boylam) if h["dilim"] in ("Europe/Istanbul", "Asia/Istanbul", "Turkey") else None
        ad, ulke = ad or "Bulunduğun yer", "Türkiye" if ad else ""
    return {"city": ad, "country": ulke, "current_degree": round(h["derece"]), "condition": h["yazi"], "humidity": round(h["nem"]),
            "feelslike_c": round(h["hissedilen"]), "ruzgar": round(h["ruzgar"]), "tema": h["tema"], "gunduz": h["gunduz"], "error": None}


def get_weather_data(query_location):
    """Yer adı veya "enlem,boylam" için güncel hava. Hata varsa yalnızca "error" dolu gelir ve önbelleğe girmez."""
    sorgu = str(query_location or "").strip()
    if not sorgu:
        return {"error": "Konum bekleniyor."}
    try:
        return _hava(sorgu)
    except Hata as e:
        return {"error": str(e)}
