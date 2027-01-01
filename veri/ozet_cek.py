"""Film ve dizilere Türkçe kısa özet, listeye eksik Türk yapımlarını ekler: python veri/ozet_cek.py [klasör]

Metinler Türkçe Vikipedi'dendir (CC BY-SA 4.0). Sayfaları tek tek istemek Vikipedi'yi yorduğu için
aylık döküm Hugging Face'ten iner (yaklaşık 750 MB, verilen klasörde saklanır). Çalıştırmadan önce
film_cek.py listesi hazır olmalı. Yalnızca bu betik için: pip install pyarrow
"""
import gzip
import json
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests

import film_cek
from film_cek import AD_EKI, hepsini_sor, parcala
from turler import kucult, turkce_turler

DEPO = "https://huggingface.co/{}datasets/omarkamali/wikipedia-monthly/"
AY = "20261001"
DOSYA = Path(__file__).with_name("ozetler.json.gz")
UZUN, KISA = 260, 90

KONU_BASLIGI = re.compile(r"^(filmin |dizinin )?(konu|konusu|özet|özeti|hikâye|hikaye|hikâyesi|hikayesi|öykü|öyküsü|olay örgüsü|öncül|konu özeti|senaryo özeti)$", re.I)
KONU_CUMLESI = re.compile(r"anlat(?:ıyor|ır|maktadır|ıl|an\b)|konu (?:al|ed)|konusu|hik[âa]yesi|öyküsü|odaklan|etrafında (?:geç|dön|şekil)|üzerinde dön|mücadelesi|ele al|yaşadıkları|başından geçen|betimle|işle(?:r|n|mek)|dönüşme", re.I)
# Özet diye alınmaması gereken cümleler: künye, gişe, yayın bilgisi
KESIN_KUNYE = re.compile(r"senary|yönetmen|yapımcı|gişe|vizyon|gösterim|ödül|hasılat|IMDb|festival|izleyici|reyting|yayınla|yayımla|bölümün|^Oyuncular|\+", re.I)
KUNYE = re.compile(r"senary|yönetmen|yapımcı|başrol|oyuncu|gişe|vizyon|gösterim|yayı[nm]|ödül|uyarlan|sezon|bölüm|kanal|çekim|IMDb|romanı|devam filmi|festival|izleyici|hasılat|müzik", re.I)
COP = re.compile(r"küçükresim|upright|^\W*$|\||^(dosya|resim|file):|^\+|Yayın yılı", re.I | re.M)
ISTENMEYEN = re.compile(r"erotik|erotizm|seks film|seks furya|pornograf|yetişkin film", re.I)
# "..., 1974 yapımı bir Türk filmidir." biçimindeki ilk cümle
TURK_YAPIMI = re.compile(r"\bTürk(?:iye yapımı|çe)?\b(?: [^\s.,;()]+){0,6}? (film|dizi|sitkom|mini ?dizi)(?:i|si)?(?:dir|ydi|ydı|dı|di)?(?=[\s.,;]|$)", re.I)
OYUNCU_BASLIGI = re.compile(r"^(başlıca )?(oyuncular|oyuncu kadrosu|kadro|oyuncu kadrosu ve karakterler|oyuncular ve karakterler|başroller)$", re.I)
OYUNCU = re.compile(r"^(?!En İyi|Filmin|Dizinin|Konuk|Ana |.*(?:Oyuncu|Karakter|Açıklama|Rol\b|Bölüm))(?:[A-ZÇĞİÖŞÜÂ][\w.'’]*\s){1,2}[A-ZÇĞİÖŞÜÂ][\w.'’]+(?:-\w+)?(?=\s*(?:$|[–,(:…]|-\s))")
KISI_LISTE = re.compile(r"\((?:d\.|[^)]*doğum|\d{1,2} [A-ZÇĞİÖŞÜ]\w+ \d{4})|\d{4} ?[–-] ?\d{1,2} [A-ZÇĞİÖŞÜ]|anlam|oyuncu(?:su|sudur|dur)\b|festival|ödül|liste|bölümleri|albüm|şarkı|bölümü|karakter|roman|şirket|yönetmeni?d?i?r?,|kanal[ıi]d", re.I)


def cumleler(metin):
    """Kısaltma ve sıra sayısındaki noktada bölmez: "21. yüzyıl", "Dr. Kemal"."""
    parcalar = re.split(r"(?<=[^\d\s][^\d\sA-ZÇĞİÖŞÜ][.!?…])(?<! Dr\.)(?<! Av\.)(?<! vb\.)(?<! Hz\.)(?<! St\.)(?<! Mr\.)(?<!Mrs\.)\s+(?=[\"'“A-ZÇĞİÖŞÜ0-9])", metin)
    return [c.strip() for c in parcalar if c.strip()]


def duzelt(metin):
    metin = re.sub(r"\[[^\]]*\]|''+|^\s*(?:Videosu|Fragmanı) (?=[A-ZÇĞİÖŞÜ])", "", metin)
    metin = re.sub(r"\s*\([^()]{60,}\)", "", metin)
    metin = re.sub(r"\((?:[\s,;:]|İngilizce:?)*\)", "", metin)
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", metin)).strip()


def kisalt(liste):
    """İlk cümlelerle durur: gerisi genellikle sonu ele verir."""
    sonuc = ""
    for c in liste:
        if sonuc and len(sonuc) + len(c) > UZUN:
            break
        sonuc = f"{sonuc} {c}".strip()
        if len(sonuc) >= KISA:
            break
    if len(sonuc) > UZUN:
        sonuc = sonuc[:UZUN].rsplit(" ", 1)[0].rstrip(",;: ") + "…"
    return sonuc if len(sonuc) >= 40 else ""


def ozetle(metin):
    satirlar = [s.strip() for s in metin.split("\n")]
    giris, konu, icinde, basladi = [], [], False, False
    for s in satirlar:
        baslik = s.strip("= ")
        if KONU_BASLIGI.match(baslik):
            icinde, basladi = True, True
        elif icinde and s and len(s) < 45 and not re.search(r"[.!?…:,]$", s):
            if konu:
                break
        elif icinde and not COP.search(s) and len(s) > 30:
            konu.append(s)
        elif not basladi and s and len(s) < 45 and not s.endswith("."):
            basladi = True
        elif not basladi and not COP.search(s):
            giris.append(s)
    giris = [c for c in cumleler(duzelt(" ".join(giris)))[1:] if KONU_CUMLESI.search(c) and not KESIN_KUNYE.search(c)]
    return (kisalt([c for c in giris if not KUNYE.search(c)])
            or kisalt([c for c in cumleler(duzelt(" ".join(konu[:3]))) if c[-1] in ".!?…”\"" and not KESIN_KUNYE.search(c)])
            or kisalt(giris))


def oyuncular(metin):
    """İlk üç oyuncu. Konusu yazılmamış Yeşilçam filmlerinde izleyiciye en çok bunu söyler."""
    satirlar = iter(metin.split("\n"))
    if not any(OYUNCU_BASLIGI.match(s.strip("= ")) for s in satirlar):
        return []
    adlar = [m[0] for s, _ in zip(satirlar, range(12)) if (m := OYUNCU.match(s.strip(" *•")))]
    return list(dict.fromkeys(adlar))[:3]


def turk_yapimi(baslik, metin):
    """Wikidata'da Türk yapımı diye işaretlenmemiş film veya dizi; değilse None."""
    ilk = (cumleler(duzelt(metin[:700])) or [""])[0]
    bulunan = TURK_YAPIMI.search(ilk)
    yil = re.search(r"\b(19[2-9]\d|20[0-4]\d)\b", ilk)
    ad = AD_EKI.sub("", baslik)
    if not bulunan or not yil or int(yil[1]) > date.today().year or KISI_LISTE.search(f"{baslik} {ilk}") or not ilk.startswith(ad[:12]):
        return None
    return {"ad": ad, "tip": "Film" if bulunan[1].lower() == "film" else "Dizi", "yil": int(yil[1]),
            "tur": turkce_turler([re.sub(r"\btarih(?:in|li|te|i\b)\w*", "", ilk)]), "ulke": ["Türkiye"], "yonetmen": [], "yerli": True}


def indir(klasor):
    liste = requests.get(DEPO.format("api/") + f"tree/main/{AY}/tr/train", timeout=60).json()

    def al(x):
        hedef = klasor / Path(x["path"]).name
        if not hedef.exists() or hedef.stat().st_size != x["size"]:
            y = requests.get(DEPO.format("") + "resolve/main/" + x["path"], timeout=120)
            y.raise_for_status()
            hedef.write_bytes(y.content)
        return hedef
    with ThreadPoolExecutor(6) as h:
        return list(h.map(al, liste))


def main():
    import pyarrow.parquet as pq

    klasor = Path(sys.argv[1] if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / "vikipedi-tr")
    klasor.mkdir(parents=True, exist_ok=True)
    with gzip.open(film_cek.DOSYA, "rt", encoding="utf-8") as d:
        filmler = {f["id"]: f for f in json.load(d)}
    sayfalar = {s["t"]: s["f"] for s in hepsini_sor(
        f"SELECT ?f ?t {{ VALUES ?f {{ {p} }} ?a schema:about ?f; schema:isPartOf <https://tr.wikipedia.org/>; schema:name ?t }}"
        for p in parcala(list(filmler), 700))}
    print(len(sayfalar), "Vikipedi sayfası", flush=True)

    bilinen = {(kucult(f["ad"]), f["yil"]) for f in filmler.values()}
    ozetler, yeni, atilan = {}, [], []
    for dosya in indir(klasor):
        for s in pq.read_table(dosya, columns=["id", "title", "text"]).to_pylist():
            kimlik = sayfalar.get(s["title"])
            aday = None if kimlik or "Türk" not in s["text"][:700] else turk_yapimi(s["title"], s["text"])
            if not kimlik and not aday:
                continue
            if ISTENMEYEN.search(s["text"][:500]):
                atilan += [kimlik] if kimlik else []
                continue
            ozet, kadro = ozetle(s["text"]), oyuncular(s["text"])
            if kimlik and (ozet or kadro):
                ozetler[kimlik] = [s["title"], ozet, kadro]
            elif aday and (kucult(aday["ad"]), aday["yil"]) not in bilinen:
                yeni.append({"id": "vp" + s["id"]} | aday)
                if ozet or kadro:
                    ozetler["vp" + s["id"]] = [s["title"], ozet, kadro]
    with open(DOSYA, "wb") as h, gzip.GzipFile(fileobj=h, mode="wb", mtime=0) as g:
        g.write(json.dumps({"ozet": ozetler, "yeni": sorted(yeni, key=lambda f: (-f["yil"], f["id"])), "atilan": sorted(atilan)},
                           ensure_ascii=False, separators=(",", ":")).encode())
    print(sum(bool(o[1]) for o in ozetler.values()), "özet,", sum(bool(o[2]) for o in ozetler.values()), "oyuncu kadrosu,", len(yeni), "yeni Türk yapımı,", len(atilan), "atılan,", DOSYA.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
