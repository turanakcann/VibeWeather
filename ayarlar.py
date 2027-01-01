"""API anahtarlarını tek yerden okur; eksik olanı kullanıcıya adıyla söyler."""
import os

from dotenv import load_dotenv

load_dotenv()

# Yayındaki kurulum GPT_API_KEY kullanıyor olabilir; eski ad da okunur.
ANAHTARLAR = {
    "OPENAI_API_KEY": ("OPENAI_API_KEY", "GPT_API_KEY"),
    "WEATHER_API_KEY": ("WEATHER_API_KEY",),
    "PINECONE_API_KEY": ("PINECONE_API_KEY",),
}
# Hava durumu anahtarsız çalışır; bu yalnızca Open-Meteo yanıt vermezse kullanılır.
ISTEGE_BAGLI = {"WEATHER_API_KEY"}


def anahtar(ad):
    for aday in ANAHTARLAR[ad]:
        deger = (os.getenv(aday) or "").strip()
        if deger:
            return deger
    return None


def eksik_anahtarlar():
    return [ad for ad in ANAHTARLAR if ad not in ISTEGE_BAGLI and not anahtar(ad)]
