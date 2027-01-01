"""Film ve dizi listesini Wikidata'dan yeniler: python veri/film_cek.py

Wikidata anahtar istemez, verisi CC0'dır (kamu malı). Uygulama bu betiği çalıştırmaz;
hazır listeyi veri/filmler.json.gz dosyasından okur.
"""
import gzip
import json
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))
from turler import turkce_turler  # noqa: E402

ADRES = "https://query.wikidata.org/sparql"
DOSYA = Path(__file__).with_name("filmler.json.gz")
SINIFLAR = {
    "Q11424": "Film", "Q24862": "Film", "Q506240": "Film", "Q202866": "Film", "Q29168811": "Film", "Q20650540": "Film",
    "Q5398426": "Dizi", "Q1259759": "Dizi", "Q581714": "Dizi", "Q117467246": "Dizi", "Q63952888": "Dizi",
}
# Animasyon Wikidata'da çoğunlukla tür değil sınıftır; tür listesine elle eklenir.
ANIMASYON = {"Q202866", "Q29168811", "Q20650540", "Q581714", "Q117467246", "Q63952888"}
# En az bu kadar dilde sayfası olanlar "bilinen" sayılır. Türk yapımlarının hepsi alınır:
# yapım ülkesi Türkiye veya özgün dili Türkçe olanlar, kanalı Türkiye'de olan diziler.
ESIK = 15
TURK_KOSULLARI = ("?f wdt:P495 wd:Q43.", "?f wdt:P364 wd:Q256.", "?f wdt:P449/wdt:P17 wd:Q43.")
TURK_SINIFLARI = {"Q17517379": "Film", "Q93204": "Film", "Q526877": "Dizi", "Q89273633": "Dizi", "Q117467240": "Dizi"}
# Vikipedi'nin ayırt etmek için eklediği "(film)", "(2021, çizgi dizi)" gibi ekler
AD_EKI = re.compile(r"\s*\([^()]*(film|dizi|series|tv)[^()]*\)$", re.I)
EN_ESKI = 1920
ISTENMEYEN = re.compile(r"porn|erotik|erotic|hentai|ecchi|sexploitation|commedia sexy|nunsploitation|nazi exploitation|bdsm|snuff", re.I)


def sor(sorgu):
    for deneme in range(5):
        bekle = 5 * (deneme + 1)
        try:
            y = requests.post(ADRES, data={"query": sorgu}, timeout=70, headers={
                "Accept": "application/sparql-results+json", "User-Agent": "film-listesi/1.0 (python-requests)"})
            if y.status_code == 200:
                return [{k: v["value"].rsplit("/entity/", 1)[-1] for k, v in s.items()} for s in y.json()["results"]["bindings"]]
            bekle = int(y.headers.get("Retry-After", bekle))
        except (requests.RequestException, ValueError) as e:  # yanıt yarıda kesilebiliyor
            print("yeniden deneniyor:", type(e).__name__, flush=True)
        time.sleep(bekle)
    raise RuntimeError("Wikidata yanıt vermedi")


def hepsini_sor(sorgular):
    """Sırayı koruyarak üçerli sorar; Wikidata bir adrese en çok beş eşzamanlı sorgu tanır."""
    with ThreadPoolExecutor(3) as h:
        for satirlar in h.map(sor, sorgular):
            yield from satirlar


def parcala(liste, n):
    return [" ".join("wd:" + q for q in liste[i:i + n]) for i in range(0, len(liste), n)]


def adlar(kimlikler, n=400):
    """Türkçe ad, yoksa evrensel ad, yoksa İngilizce ad."""
    sonuc = defaultdict(dict)
    for s in hepsini_sor(f'SELECT ?f ?l (LANG(?l) AS ?d) {{ VALUES ?f {{ {p} }} ?f rdfs:label ?l. FILTER(LANG(?l) IN ("tr","mul","en")) }}'
                         for p in parcala(sorted(kimlikler), n)):
        sonuc[s["f"]][s["d"]] = s["l"]
    return {k: v.get("tr") or v.get("mul") or v.get("en") for k, v in sonuc.items()}


def main():
    tur, bilinirlik, animasyon = {}, {}, set()
    yerli = set()
    isler = [(sinif, ad, "", ESIK) for sinif, ad in SINIFLAR.items()]
    isler += [(sinif, ad, kosul, 0) for sinif, ad in (SINIFLAR | TURK_SINIFLARI).items() for kosul in TURK_KOSULLARI]
    with ThreadPoolExecutor(3) as h:
        yanitlar = h.map(sor, (f"SELECT DISTINCT ?f ?s {{ {kosul} ?f wdt:P31 wd:{sinif}; wikibase:sitelinks ?s. FILTER(?s>={esik}) }}"
                               for sinif, _, kosul, esik in isler))
        for (sinif, ad, kosul, _), satirlar in zip(isler, yanitlar):
            for s in satirlar:
                tur.setdefault(s["f"], ad)
                bilinirlik[s["f"]] = int(s["s"])
                if sinif in ANIMASYON:
                    animasyon.add(s["f"])
                if kosul:
                    yerli.add(s["f"])
    print(len(tur), "aday,", len(yerli), "yerli", flush=True)

    turler, ulkeler, yonetmen, yil = (defaultdict(set) for _ in range(4))
    for s in hepsini_sor(f"SELECT ?f ?o ?v {{ VALUES ?f {{ {p} }} {{ ?f wdt:P136 ?v. BIND('t' AS ?o) }} UNION {{ ?f wdt:P495 ?v. BIND('u' AS ?o) }}"
                         f" UNION {{ ?f wdt:P57 ?v. BIND('y' AS ?o) }} UNION {{ ?f wdt:P577|wdt:P580 ?t. BIND(STR(YEAR(?t)) AS ?v) BIND('z' AS ?o) }} }}"
                         for p in parcala(sorted(tur), 500)):
        {"t": turler, "u": ulkeler, "y": yonetmen, "z": yil}[s["o"]][s["f"]].add(s["v"])
    print("ayrıntılar tamam", flush=True)

    ad = adlar(tur)
    ek = adlar({q for d in (turler, ulkeler, yonetmen) for k in d.values() for q in k if q.startswith("Q")})
    liste = []
    for f in sorted(tur, key=lambda q: (-bilinirlik[q], q)):
        ham = ["animasyon"] * (f in animasyon) + [ek[q] for q in turler[f] if ek.get(q)]
        t = turkce_turler(ham)
        y = min((int(v) for v in yil[f] if v.isdigit()), default=None)
        if not ad.get(f) or ad[f] == f or any(ISTENMEYEN.search(x) for x in ham):
            continue
        # Türk yapımlarının yarısında tür, bir kısmında yıl yazmıyor; bunlar yine de alınır.
        if (y and not EN_ESKI <= y <= date.today().year) or (f not in yerli and not (t and y)):
            continue
        liste.append({"id": f, "ad": AD_EKI.sub("", ad[f]), "tip": tur[f], "yil": y, "tur": t,
                      "ulke": sorted({ek[q] for q in ulkeler[f] if ek.get(q)})[:3],
                      "yonetmen": sorted({ek[q] for q in yonetmen[f] if ek.get(q)})[:2] if tur[f] == "Film" else []} | ({"yerli": True} if f in yerli else {}))
    with open(DOSYA, "wb") as h, gzip.GzipFile(fileobj=h, mode="wb", mtime=0) as g:
        g.write(json.dumps(liste, ensure_ascii=False, separators=(",", ":")).encode())
    print(len(liste), "yapım yazıldı,", DOSYA.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
