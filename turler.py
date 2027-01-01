"""Wikidata ve Hugging Face tür adlarını kısa Türkçe türlere çevirir.

Kaynaklarda 700'e yakın tür adı var, çoğu İngilizce veya bozuk çeviri ("polis oyunu" gibi).
Bir ad birden çok türe açılabilir: "crime drama film" -> Dram, Suç. Karşılığı olmayan atılır.
"""
import re

# Sıra, ekranda görünme sırasıdır.
KURALLAR = [(ad, re.compile(kok)) for ad, kok in (
    ("Animasyon", r"animas|animat|cartoon|animation|puppet|kukla|marionette"),
    ("Anime", r"\banime\b|manga|isekai|\bmeka\b|mahō|super robot|spokon"),
    ("Belgesel", r"(?<!pseudo-)(?<!kurgu )(?<!yarı )(belgesel|documenta|docu-|rockumentary)"),
    ("Mokümanter", r"mokümanter|pseudo-documentary|kurgu belgesel|yarı belgesel|found footage"),
    ("Durum komedisi", r"durum komedi|sitcom"),
    ("Kara mizah", r"kara (komedi|mizah)|black comedy|black sitcom"),
    ("Komedi", r"komedi|comed|güldürü|mizah|humor|slapstick|skeç|sketch show|stand-up|\bfars\b|stoner"),
    ("Romantik", r"romant|romance|romans\b|\başk\b|chick flick"),
    ("Dram", r"dram|trajedi|acıklı|sageuk|social problem"),
    ("Melodram", r"melodram"),
    ("Pembe dizi", r"pembe dizi|soap|telenov"),
    ("Aksiyon", r"aksiyon|(?<!live-)(?<!live )\baction\b|vigilante|silahlı kızlar|chase film"),
    ("Macera", r"macera|adventure|hazine|pirate|swashbuckler|treasure"),
    ("Bilim kurgu", r"bilim ?-?kurgu|science fiction|sci-?fi|bilimsel fantezi|uzay|\bspace\b|alien|extraterrestrial|siberpunk|punk|tokusatsu|techno|tech[ -]noir|buhar çılgın"),
    ("Fantastik", r"fantas|fantez|sword and sorcery|büyü|isekai|mahō|magic|witch|xianxia"),
    ("Süper kahraman", r"süper kahraman|superhero"),
    ("Korku", r"korku|horror|slasher|splatter|gore|giallo|işkenceci|satanic|cannibal"),
    ("Gerilim", r"gerilim|thriller|suspense|entrika"),
    ("Gizem", r"gizem|myster|whodunit|occult"),
    ("Suç", r"suç|crime|gangster|mafya|hood film|outlaw|poliziotteschi|giallo"),
    ("Polisiye", r"polisiye|polis oyunu|police|cop film|detective|dedektif|sherlock|procedural|hard-boiled"),
    ("Kara film", r"kara film|noir\b"),
    ("Casusluk", r"casus|\bspy\b|espionage"),
    ("Soygun", r"soygun|heist"),
    ("Savaş", r"savaş|\bwar\b|military|asker[iî]|partisan|holocaust"),
    ("Western", r"western|vestern|kovboy|ostern"),
    ("Dövüş sanatları", r"dövüş|martial|kung fu|ninja|wuxia|samurai"),
    ("Tarihî", r"(?<!alternatif )tarih|(?<!alternate )histor|medieval|period film|kostümlü|sageuk|jidaigeki|samurai|knight|kılıç ve sandalet|antiquity"),
    ("Alternatif tarih", r"almaşık|alternatif tarih|alternate history"),
    ("Biyografi", r"biyograf|biograph"),
    ("Müzikal", r"müzikal|musical|müzikli"),
    ("Müzik", r"müzik(?!al|li)|music(?!al)|concert|rockumentary"),
    ("Aile", r"aile|family"),
    ("Çocuk", r"çocuk|children|okul öncesi"),
    ("Gençlik", r"gençlik|genç |teen|coming-of-age|high school|college|school|ergenlik|reşit"),
    ("Arkadaşlık", r"buddy"),
    ("Spor", r"\bspor|sport|futbol|football|boks|boxing|basketball|hockey|athletic|güreş|surf film"),
    ("Psikolojik", r"psikoloj|psycholog"),
    ("Doğaüstü", r"doğaüstü|supernatural|paranormal"),
    ("Vampir", r"vampir"),
    ("Zombi", r"zombi"),
    ("Kurt adam", r"werewolf"),
    ("Hayalet", r"ghost"),
    ("Canavar", r"canavar|monster|kaij|natural horror"),
    ("Distopya", r"distop|dystop|karşı ütopya"),
    ("Kıyamet sonrası", r"kıyamet|apocalyp"),
    ("Hayatta kalma", r"hayatta kalma|survival"),
    ("Felaket", r"felaket|disaster"),
    ("Zaman yolculuğu", r"zaman yolculuğu|time-travel|time slip"),
    ("Hapishane", r"prison"),
    ("Hukuk", r"hukuk|yasal|trial|legal"),
    ("Tıp", r"medical"),
    ("Siyasi", r"siyasi|politi(k|cal)"),
    ("Hiciv", r"hiciv|yergi|satir"),
    ("Parodi", r"parodi|mockbuster"),
    ("Masal", r"masal(?!a)|fairy tale"),
    ("Yılbaşı", r"christmas"),
    ("Yol hikâyesi", r"yol filmi|road movie"),
    ("Epik", r"epik"),
    ("LGBTİ+", r"lgbt|lesbian|transgender|gay-|intersex"),
    ("Bağımsız", r"bağımsız"),
    ("Sanat filmi", r"sanat filmi|arthouse|deneysel|sürreal|gerçeküst|surreal|avangart|auteur"),
    ("Sessiz film", r"sessiz"),
    ("Uyarlama", r"uyarlama|uyarlanan|based on a book"),
    ("Televizyon programı", r"reality|talk.show|oyun şov|game show|talent show|varyete|quiz|cooking show|paranormal television program"),
    ("Kısa film", r"kısa film"),
)]


def kucult(metin):
    return metin.replace("İ", "i").replace("I", "ı" if re.search("[çğıöşüÇĞİÖŞÜ]", metin) else "i").lower()


def turkce_turler(adlar):
    kucuk = [kucult(a) for a in adlar]
    bulunan = [ad for ad, kok in KURALLAR if any(kok.search(k) for k in kucuk)]
    # Özel olan varken genelini de yazmak kalabalık eder.
    if "Melodram" in bulunan and "Dram" in bulunan and not any("dram" in k.replace("melodram", "") for k in kucuk):
        bulunan.remove("Dram")
    return bulunan
