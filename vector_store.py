import gzip
import json
import random
import re
from datetime import date
from pathlib import Path

import streamlit as st
import time
from sentence_transformers import SentenceTransformer
from datasets import load_dataset
from pinecone import Pinecone, ServerlessSpec
from ayarlar import anahtar
from icecekler import ICECEKLER
from turler import kucult, turkce_turler

INDEX_NAME = "vibeweather-db"
# Liste değişince sondaki sayıyı artır: yayındaki uygulama yeni listeyi o zaman yükler.
ALANLAR = {"movies": "movies-5", "drinks": "drinks-4"}
FILM_DOSYASI = Path(__file__).parent / "veri" / "filmler.json.gz"
OZET_DOSYASI = FILM_DOSYASI.with_name("ozetler.json.gz")
ELLE_OZET = FILM_DOSYASI.with_name("elle_ozetler.json")
ARASTIRMA = FILM_DOSYASI.with_name("arastirma_ozetleri.json.gz")
PINECONE_API_KEY = anahtar("PINECONE_API_KEY")

# --- EKSTRA MANUEL FİLM/DİZİ LİSTESİ (ÖZEL SEÇKİ) ---
MANUAL_MOVIES = [
    # TÜRK YAPIMLARI
    {"title": "Gibi", "type": "Dizi", "genre": "Komedi", "summary": "Yılmaz ve İlkkan'ın sıradan hayatlarında başlarına gelen tuhaf, absürt ve komik olaylar silsilesi.", "context": "komedi türk dizisi absürt eğlenceli gülmek"},
    {"title": "Şahsiyet", "type": "Dizi", "genre": "Suç/Dram", "summary": "Emekli adliye memuru Agâh Beyoğlu'nun, Alzheimer teşhisi konduktan sonra yıllardır planladığı cinayetleri işlemeye başlaması.", "context": "suç polisiye gerilim türk dizisi ödüllü"},
    {"title": "Bir Başkadır", "type": "Dizi", "genre": "Dram", "summary": "Farklı sosyo-ekonomik geçmişlerden gelen insanların yollarının İstanbul'da kesişmesi ve birbirlerinin hayatlarına dokunması.", "context": "dram istanbul toplumsal gerçekçi türk"},
    {"title": "Kış Uykusu", "type": "Film", "genre": "Dram", "summary": "Nuri Bilge Ceylan'ın başyapıtı. Emekli bir tiyatrocunun Kapadokya'daki otelinde kışın bastırmasıyla yaşadığı içsel krizler.", "context": "sanat filmi kış karlı kapadokya ağır melankolik"},
    {"title": "Ölümlü Dünya", "type": "Film", "genre": "Komedi/Aksiyon", "summary": "Nesillerdir kiralık katillik yapan Mermer ailesinin, örgütle ters düşüp hayatta kalma mücadelesi verirken yaşadığı komik olaylar.", "context": "komedi aksiyon türk aile eğlenceli"},

    # YABANCI DİZİLER (GÜNCEL & KÜLT)
    {"title": "Succession", "type": "Dizi", "genre": "Dram/Hiciv", "summary": "Küresel bir medya imparatorluğunu yöneten Roy ailesinin içindeki güç savaşları, ihanetler ve trajikomik olaylar.", "context": "iş dünyası güç savaşı zenginlik dram entrika"},
    {"title": "Severance", "type": "Dizi", "genre": "Bilim Kurgu/Gerilim", "summary": "Bir şirketin çalışanlarının iş ve özel hayat anılarını cerrahi bir işlemle ayırması sonucu ortaya çıkan gizemli olaylar.", "context": "gizem ofis distopya beyin yakan gerilim"},
    {"title": "The Bear", "type": "Dizi", "genre": "Dram/Komedi", "summary": "Genç ve yetenekli bir şefin, ailesinin salaş sandviç dükkanını devralıp onu bir restorana dönüştürme çabası ve mutfak kaosu.", "context": "mutfak stres kaos tutku yemek"},
    {"title": "Ted Lasso", "type": "Dizi", "genre": "Komedi/Spor", "summary": "Amerikan futbolu koçu Ted Lasso'nun, hiç bilmediği İngiliz futbol takımını yönetmek için İngiltere'ye gitmesi ve iyimserliğiyle herkesi değiştirmesi.", "context": "iyi hissettiren feel good pozitif komedi spor"},
    {"title": "Dark", "type": "Dizi", "genre": "Bilim Kurgu/Gizem", "summary": "Almanya'da bir kasabada kaybolan çocukların ardından ortaya çıkan zaman yolculuğu ve paradokslarla dolu karmaşık bir hikaye.", "context": "zaman yolculuğu kafa karıştırıcı gizem karanlık yağmurlu"},
    {"title": "Fleabag", "type": "Dizi", "genre": "Komedi/Dram", "summary": "Londra'da yaşayan, zeki, kederli ve öfkeli bir kadının modern hayatla başa çıkma çabası. Dördüncü duvarı yıkan bir anlatım.", "context": "komedi dram ingiliz modern yalnızlık"},

    # ANIME & ANİMASYON
    {"title": "Spirited Away (Ruhların Kaçışı)", "type": "Film", "genre": "Anime/Fantastik", "summary": "Küçük Chihiro'nun ruhlar dünyasında kaybolması ve ailesini kurtarmak için verdiği büyülü mücadele. Studio Ghibli klasiği.", "context": "anime fantastik büyüleyici renkli huzurlu"},
    {"title": "Cowboy Bebop", "type": "Dizi", "genre": "Anime/Bilim Kurgu", "summary": "Gelecekte geçen, uzay kovboylarının maceralarını caz müzikleri eşliğinde anlatan stilize bir anime.", "context": "anime uzay aksiyon caz müzik cool"},
    {"title": "Arcane", "type": "Dizi", "genre": "Animasyon/Aksiyon", "summary": "Piltover ve Zaun şehirleri arasındaki çatışmanın ortasında kalan iki kız kardeşin hikayesi. Görsel bir şölen.", "context": "animasyon aksiyon fantastik görsel şölen"},

    # FİLMLER (MODA GÖRE)
    {"title": "Blade Runner 2049", "type": "Film", "genre": "Bilim Kurgu", "summary": "Distopik bir gelecekte, sırları açığa çıkaran bir replicant avcısının hikayesi. Muazzam görsellik ve atmosfer.", "context": "görsel şölen bilim kurgu distopya neon karanlık"},
    {"title": "Grand Budapest Hotel", "type": "Film", "genre": "Komedi/Macera", "summary": "Wes Anderson'ın simetrik ve renkli dünyasında geçen, bir otel görevlisi ve lobicinin maceraları.", "context": "renkli eğlenceli estetik masalsı"},
    {"title": "Pride & Prejudice (2005)", "type": "Film", "genre": "Romantik/Dram", "summary": "Jane Austen'ın klasik romanından uyarlama. Elizabeth Bennet ve Bay Darcy'nin gurur ve önyargı dolu aşk hikayesi.", "context": "romantik dönem filmi aşk yağmurlu duygusal"},
    {"title": "The Batman (2022)", "type": "Film", "genre": "Aksiyon/Suç", "summary": "Gotham'ın karanlık sokaklarında seri katil Riddler'ın peşine düşen dedektif Batman'in noir tarzı hikayesi.", "context": "karanlık yağmurlu suç aksiyon dedektif"},
    {"title": "Knives Out", "type": "Film", "genre": "Gizem/Komedi", "summary": "Ünlü bir yazarın ölümünün ardından, eksantrik bir dedektifin tuhaf aile üyelerini sorgulayarak cinayeti çözmesi.", "context": "gizem dedektif katil kim eğlenceli"},
    {"title": "About Time", "type": "Film", "genre": "Romantik/Fantastik", "summary": "Zamanda yolculuk yapabildiğini keşfeden bir gencin, bu yeteneğini aşk hayatını düzeltmek için kullanması.", "context": "romantik duygusal iyi hissettiren aşk"},
    {"title": "Interstellar", "type": "Film", "genre": "Bilim Kurgu", "summary": "İnsanlığın sonu gelirken, yaşanabilir yeni gezegenler bulmak için solucan deliğinden geçen bir grup astronotun hikayesi.", "context": "uzay bilim kurgu epik duygusal hans zimmer"},
    {"title": "Whiplash", "type": "Film", "genre": "Dram/Müzik", "summary": "Genç bir baterist ve onun sınırlarını zorlayan acımasız hocası arasındaki psikolojik savaş.", "context": "gerilim müzik tutku hırs"},
    {"title": "Paddington 2", "type": "Film", "genre": "Aile/Komedi", "summary": "Londra'ya yerleşen sevimli ayı Paddington'ın, teyzesine hediye almak için çalışması ve bir hırsızlık olayına karışması.", "context": "aile sıcak sevimli mutlu eden"},
    {"title": "Chungking Express", "type": "Film", "genre": "Romantik/Dram", "summary": "Wong Kar-wai'nin yönettiği, Hong Kong'da geçen, melankolik ve stilize iki aşk hikayesi.", "context": "sanat filmi melankolik aşk estetik gece"},
    {"title": "Parasite", "type": "Film", "genre": "Gerilim/Kara Komedi", "summary": "Yoksul Kim ailesinin, zengin Park ailesinin evine yavaş yavaş sızmasıyla gelişen olaylar.", "context": "gerilim oscarlı kore sosyal eleştiri"},
    {"title": "Before Sunrise", "type": "Film", "genre": "Romantik", "summary": "Viyana'da trende tanışan iki gencin, sabaha kadar şehri gezip hayat ve aşk üzerine sohbet etmeleri.", "context": "romantik sohbet gezi aşk samimi"},
    {"title": "The Menu", "type": "Film", "genre": "Gerilim/Korku", "summary": "Ünlü bir şefin özel adasındaki restoranına giden bir çiftin, menüdeki şok edici sürprizlerle karşılaşması.", "context": "gerilim yemek gizem karanlık"},
    {"title": "Everything Everywhere All At Once", "type": "Film", "genre": "Bilim Kurgu/Aksiyon", "summary": "Sıradan bir kadının, dünyayı kurtarmak için çoklu evrenlerdeki diğer versiyonlarıyla bağlantı kurması.", "context": "kaos aksiyon eğlenceli duygusal aile"}
]

# Yan menüdeki film türü -> Wikidata ve Hugging Face tür adlarında aranan kökler, aramaya eklenen ruh hâli
FILM_TURLERI = {
    "Aksiyon / Macera": (r"aksiyon|macera|action|adventure|savaş|dövüş|martial", "hareketli heyecanlı tempolu"),
    "Bilim Kurgu / Fantastik": (r"bilim ?-?kurgu|fantas|science fiction|scifi|distopya|dystop|süper kahraman|superhero", "hayal gücü uzay büyülü başka dünya"),
    "Komedi": (r"komedi|comedy|sitcom|parodi|hiciv", "eğlenceli neşeli gülmek iyi hissettiren"),
    "Dram": (r"dram", "duygusal derin gerçekçi"),
    "Gerilim / Gizem": (r"gerilim|gizem|thriller|mystery", "merak karanlık gizemli yağmurlu"),
    "Korku": (r"korku|horror|slasher", "karanlık gece ürkütücü sisli"),
    "Romantik": (r"romantik|romantizm|romance|romantic|aşk", "aşk sıcacık duygusal çift"),
    "Suç / Polisiye": (r"suç|polisiye|crime|dedektif|detective|gangster|mafya|kara film|noir", "dedektif suç karanlık şehir yağmurlu"),
    "Animasyon / Anime": (r"animasyon|animated|animation|anime|manga|çizgi", "renkli aile sevimli masalsı"),
    "Belgesel / Biyografi": (r"belgesel|documenta|biyografi|biograph", "gerçek hayat öğretici ilham"),
}


def film_etiketleri(turler):
    metin = kucult(turler)
    return [ad for ad, (kok, _) in FILM_TURLERI.items() if re.search(kok, metin)]


def film_kaydi(kimlik, ad, tip, turler, ozet="", baglam="", yil=None, sira=None, tum_turler="", yerli=False, sayfa="", kadro=(), kart=None, kaynak=""):
    """Aranacak metin, ekranda görünecek metin ve süzme bilgisi."""
    etiket = film_etiketleri(tum_turler or turler)
    ruh = " ".join(FILM_TURLERI[e][1] for e in etiket)
    yerli = yerli or bool(re.search(r"\btürk|\byerli", kucult(baglam)))
    if yerli:
        etiket.append("Yerli")
    bilgi = " • ".join(x for x in (tip, str(yil or ""), turler) if x)
    kadro = ", ".join(kadro) if len(kadro) > 1 else ""  # tek ad çoğunlukla bir yan roldür
    yazi = f"**{ad}** ({bilgi})" + (f" — {ozet}" if ozet else "") + (f" Oyuncular: {kadro}." if kadro else "")
    kayit = {"text": yazi, "type": "movie", "etiket": etiket, "ad": ad, "tip": tip, "bilgi": bilgi, "ozet": ozet, "kadro": kadro, "sayfa": sayfa, "kaynak": kaynak,
             "yerli": yerli, "ozetli": bool(ozet), "kart": bool(ozet) if kart is None else kart}
    if sira is not None:
        kayit["sira"] = sira
    return kimlik, f"{ad} {tip} {turler} {ozet} {baglam} {ruh}", kayit


def film_kayitlari():
    """Özel seçki, Wikidata listesi ve Vikipedi özetleri. Hepsi repodadır, ağ gerekmez."""
    kayitlar = [film_kaydi(f"movie_manual_{i}", m["title"], m["type"], m["genre"].replace("/", ", "), m["summary"], m["context"], sira=1000)
                for i, m in enumerate(MANUAL_MOVIES)]
    with gzip.open(FILM_DOSYASI, "rt", encoding="utf-8") as d:
        filmler = json.load(d)
    with gzip.open(OZET_DOSYASI, "rt", encoding="utf-8") as d:
        vikipedi = json.load(d)
    elle = json.loads(ELLE_OZET.read_text(encoding="utf-8"))
    with gzip.open(ARASTIRMA, "rt", encoding="utf-8") as d:
        arastirma = json.load(d)
    secki = {kucult(m["title"]) for m in MANUAL_MOVIES}
    for sira, f in enumerate(filmler + vikipedi["yeni"]):
        if f["id"] in vikipedi["atilan"] or (kucult(f["ad"]) in secki and f.get("yerli")):
            continue
        # Wikidata'da Türk kanalında yayımlanan yabancı çizgi diziler de yerli işaretli; ülkesi yazıyorsa ona bakılır.
        # Listede en çok üç ülke var, üçü doluysa Türkiye sığmamış olabilir.
        yerli = f.get("yerli", False) and (not f["ulke"] or "Türkiye" in f["ulke"] or len(f["ulke"]) > 2)
        sayfa, ozet, kadro = vikipedi["ozet"].get(f["id"], ("", "", []))
        # Karşılaştırmada düzeltilen özet Vikipedi'den kısaltılanın yerine geçer; boşsa eskisi bilerek kaldırılmıştır.
        yeni, kaynak = arastirma.get(f["id"], (None, ""))
        ozet = (ozet or elle.get(f["id"], "")) if yeni is None else yeni
        ek = ", ".join(f["ulke"])
        if f["yonetmen"]:
            ek += "; yönetmen: " + ", ".join(f["yonetmen"])
        kayitlar.append(film_kaydi(f["id"], f["ad"], f["tip"], ", ".join(f["tur"][:3]), ozet, ek, yil=f["yil"], sira=sira,
                                   tum_turler=", ".join(f["tur"]), yerli=yerli, sayfa=sayfa, kadro=kadro, kaynak=kaynak))
    return kayitlar


def icecek_kayitlari():
    return [(i["id"], f"{i['ad']} {' '.join(i['etiket'])} {i['aciklama']} {i['baglam']}",
             {"text": f"**{i['ad']}** ({', '.join(i['etiket'])}): {i['aciklama']} {i.get('hazirlik', '')}".strip(), "type": "drink",
              "etiket": i["etiket"], "hava": i["hava"]}) for i in ICECEKLER]


@st.cache_resource
def load_embedding_model():
    return SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

def get_pinecone_client():
    if not PINECONE_API_KEY:
        return None
    return Pinecone(api_key=PINECONE_API_KEY)

def yukle(index, model, kayitlar, namespace):
    for i in range(0, len(kayitlar), 200):
        parca = kayitlar[i:i + 200]
        vektorler = model.encode([metin for _, metin, _ in parca], batch_size=64)
        index.upsert([{"id": k, "values": [float(x) for x in v], "metadata": m}
                      for (k, _, m), v in zip(parca, vektorler)], namespace=namespace)


def initialize_vector_db():
    pc = get_pinecone_client()
    if not pc:
        return None

    model = load_embedding_model()

    # Index var mı kontrol et, yoksa oluştur
    if INDEX_NAME not in [i.name for i in pc.list_indexes()]:
        pc.create_index(name=INDEX_NAME, dimension=384, metric="cosine",
                        spec=ServerlessSpec(cloud="aws", region="us-east-1"))
        time.sleep(15)

    index = pc.Index(INDEX_NAME)
    alanlar = index.describe_index_stats().namespaces

    def sayi(ad):
        return alanlar[ad].vector_count if ad in alanlar else 0

    filmler = film_kayitlari()
    if sayi(ALANLAR["movies"]) < len(filmler):
        yukle(index, model, filmler, ALANLAR["movies"])
        # İngilizce özetli Hugging Face verisi sonra gelir: önce yüklenseydi sayıyı doldurur,
        # yarıda kesilen yükleme tamamlanmış görünürdü.
        try:
            yukle(index, model, [
                film_kaydi(f"movie_hf_{i}", o.get("title") or "İsimsiz Film", "Dizi" if o.get("type") == "SHOW" else "Film",
                           ", ".join(turkce_turler(re.findall(r"'([^']+)'", o.get("genre") or ""))), (o.get("summary") or "")[:200], kart=False)
                for i, o in enumerate(load_dataset("gamzeyy/film_data", split="train"))
            ], ALANLAR["movies"])
        except Exception as e:
            print("Hugging Face film yükleme hatası:", e)

    icecekler = icecek_kayitlari()
    if sayi(ALANLAR["drinks"]) < len(icecekler):
        yukle(index, model, icecekler, ALANLAR["drinks"])

    return "ready"


# Havanın film aramasına eklenen karşılığı; yoksa yalnızca adında hava geçen filmler bulunuyor
HAVA_RUHU = (
    (r"yağmur|sağanak|çise", "yağmurlu akşam battaniye duygusal gizemli sıcacık"),
    (r"kar\b|karlı|tipi", "kış kar masalsı aile sıcacık"),
    (r"fırtına|gök gürültü", "karanlık gerilimli heyecanlı"),
    (r"sis|pus", "gizemli karanlık merak"),
    (r"güneş|açık", "neşeli renkli yaz macera eğlenceli"),
    (r"bulut|kapalı", "sakin düşündüren dram"),
)


def hava_ruhu(hava, derece):
    """Soğuk ama açık gecede "yaz macerası" değil, içeride izlenecek sıcacık bir şey aranır."""
    if derece is not None and derece <= 10 and re.search(r"güneş|açık", kucult(hava)):
        return "kış soğuk battaniye sıcacık aile duygusal"
    return " ".join(ruh for kok, ruh in HAVA_RUHU if re.search(kok, kucult(hava)))


ISTEMIYOR = re.compile(r"olmas[ıi]n|istemiyor|sevm[ei]|hariç|değil|dışında")


def hava_grubu(derece):
    return "soguk" if derece <= 15 else "sicak" if derece >= 25 else "ilik"


def suzgecler(namespace, secim, derece, istek):
    """Önce en dar süzgeç; yeterli sonuç çıkmazsa sıradaki denenir. Sohbetteki istek menüden önce gelir."""
    istek = kucult(istek)
    olumlu = not ISTEMIYOR.search(istek)
    menu = [secim] if secim and not secim.startswith("Karışık") else []

    if namespace == "movies":
        turler = (film_etiketleri(istek) if olumlu else []) or menu
        sartlar = [{"etiket": {"$in": turler}}] if turler else []
        if olumlu and re.search(r"\btürk|\byerli", istek):
            yerli = {"etiket": {"$in": ["Yerli"]}}
            return [{"$and": [yerli, *sartlar]}, yerli] if sartlar else [yerli]
        return sartlar or [None]

    if olumlu:
        # "Hava çok soğuk" içecek isteği değildir; sözcüğün ardından içecek gelmeli.
        for kok, ad in ((r"s[ıi]cak", "Sıcak"), (r"so[ğg]uk|buzlu|serin", "Soğuk")):
            if re.search(rf"({kok})\w* (bir |bi )?(şey|içecek|içece[ğg]|kahve|çay|iç)", istek):
                menu = [ad]
    sartlar = [{"etiket": {"$in": menu}}] if menu else []
    if derece is None or menu in (["Sıcak"], ["Soğuk"]):
        return sartlar or [None]
    hava = {"hava": {"$in": [hava_grubu(derece)]}}
    return [{"$and": [*sartlar, hava]}, *sartlar] if sartlar else [hava]


def birlestir(*sartlar):
    sartlar = [s for s in sartlar if s]
    return {"$and": sartlar} if len(sartlar) > 1 else sartlar[0] if sartlar else None


def sec(eslesmeler, adet):
    """En yakın anlam ve kalan adayların en bilinenleri; yoksa hep az bilinen filmler çıkıyor."""
    yakin = eslesmeler[:1] if any("sira" in m.metadata for m in eslesmeler) else eslesmeler[:adet]
    kalan = sorted(eslesmeler[len(yakin):], key=lambda m: m.metadata.get("sira", 10 ** 6))
    return yakin + kalan[:adet - len(yakin)]


@st.cache_data(ttl=3600)
def search_by_weather(weather_desc, namespace, secim="", istek="", top_k=4):
    pc = get_pinecone_client()
    if not pc:
        return "Bağlantı hatası"
    index = pc.Index(INDEX_NAME)
    model = load_embedding_model()

    bulunan = re.search(r"(-?\d+(?:\.\d+)?) derece", weather_desc)
    derece = float(bulunan.group(1)) if bulunan else None

    sorgu = weather_desc
    if namespace == "movies":
        # Tür seçiliyse onun sözcükleri yeter: yağmurun "gizemli"si romantik aramaya gerilim getiriyordu.
        sorgu += " " + (FILM_TURLERI[secim][1] if secim in FILM_TURLERI else hava_ruhu(weather_desc, derece))
    vektor = [float(x) for x in model.encode(sorgu)]

    secilen = []
    sartlar = suzgecler(namespace, secim, derece, istek)
    if namespace == "movies":
        # Özeti olan yapım varken özetsizi önerilmez.
        sartlar = [birlestir(s, {"ozetli": True}) for s in sartlar] + sartlar
    for suzgec in sartlar:
        results = index.query(
            vector=vektor,
            top_k=100 if namespace == "movies" else top_k,
            include_metadata=True,
            namespace=ALANLAR[namespace],
            filter=suzgec
        )
        for m in sec(list(results.matches), top_k):
            if m.metadata["text"] not in secilen:
                secilen.append(m.metadata["text"])
        if len(secilen) >= 2:
            break
    items = [f"• {t}" for t in secilen[:top_k]]
    return "\n".join(items) if items else "Öneri bulunamadı"


def karistir(liste, tur, gun=None):
    """Her gün başka sırada, "Başka öner" her basışta sıradakinden başlar; liste bitmeden aynısı gelmez."""
    liste = list(liste)
    random.Random(str(gun or date.today())).shuffle(liste)
    tur = tur % len(liste) if liste else 0
    return liste[tur:] + liste[:tur]


@st.cache_data(ttl=3600, show_spinner=False)
def film_kartlari(hava, derece, secim="", yalniz_yerli=False, tur=0):
    """Bir Türk filmi, bir yabancı film, bir dizi. Hepsinin Türkçe özeti vardır."""
    pc = get_pinecone_client()
    if not pc:
        return []
    index, model = pc.Index(INDEX_NAME), load_embedding_model()
    ruh = FILM_TURLERI[secim][1] if secim in FILM_TURLERI else hava_ruhu(hava, derece)
    vektor = [float(x) for x in model.encode(f"{hava} {derece} derece {ruh}")]
    turu = {"etiket": {"$in": [secim]}} if secim in FILM_TURLERI else None
    kartlar = []
    for tip, yerli in (("Film", True), ("Film", yalniz_yerli), ("Dizi", True if yalniz_yerli else None)):
        sart = birlestir({"kart": True}, {"tip": tip}, turu, None if yerli is None else {"yerli": yerli})
        bulunan = index.query(vector=vektor, top_k=100, include_metadata=True, namespace=ALANLAR["movies"], filter=sart).matches
        bilinen = sorted((m.metadata for m in bulunan), key=lambda m: m.get("sira", 10 ** 6))
        if not turu and not re.search(r"sis|fırtına", kucult(hava)):
            # Tür seçmeyene korku, yalnızca havası varken önerilir.
            bilinen = [m for m in bilinen if "Korku" not in m["etiket"]]
        for m in karistir(bilinen[:24], tur):
            if m["ad"] not in [k["ad"] for k in kartlar]:
                kartlar.append(dict(m))
                break
    return kartlar


def icecek_kartlari(derece, secim="", tur=0, adet=3):
    """Havaya ve seçime uyan üç ayrı çeşit: kahve, çay, meyveli... Üçü de kahve olmasın."""
    karisik = not secim or secim.startswith("Karışık")
    secili = ICECEKLER if karisik else [i for i in ICECEKLER if secim in i["etiket"]]
    uygun = [i for i in secili if hava_grubu(derece) in i["hava"]]
    if karisik and derece <= 5:
        uygun = [i for i in uygun if "Sıcak" in i["etiket"] or i["ad"] == "Boza"]
    havuz = karistir(uygun if len(uygun) >= adet else secili, 0)
    kalan = []
    for _ in range(tur + 1):  # önceki turlarda çıkanlar, liste bitene kadar yeniden gelmez
        kartlar, cesitler = [], set()
        if len(kalan) < adet:
            kalan = list(havuz)
        for zorunlu in (True, False):
            for i in list(kalan):
                cesit = next((e for e in ("Kahve", "Çay", "Alkolsüz Kokteyl", "Meyveli", "Yöresel") if e in i["etiket"]), "")
                if len(kartlar) < adet and not (zorunlu and cesit in cesitler):
                    kartlar.append(i)
                    kalan.remove(i)
                    cesitler.add(cesit)
    return kartlar
