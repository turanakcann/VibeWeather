"""Uygulamayı sahte servislerle açar: ağa çıkmaz, anahtar ve model indirmesi gerektirmez."""
import gzip
import json
import os
import sys
import types
import unittest
from unittest import mock

sys.modules["sentence_transformers"] = mock.MagicMock()
sys.modules["datasets"] = types.SimpleNamespace(load_dataset=mock.Mock(side_effect=OSError("ağ yok")))
ADLAR = ("OPENAI_API_KEY", "GPT_API_KEY", "WEATHER_API_KEY", "PINECONE_API_KEY")
for ad in ADLAR:
    os.environ[ad] = "deneme"

from streamlit.testing.v1 import AppTest

import ai_assistant
import ayarlar
import gorunum
import vector_store
import turler
import weather_set
import web_connection
from icecekler import ICECEKLER

HAVA = {"city": "İzmir", "country": "Türkiye", "current_degree": 9, "condition": "Yağmurlu",
        "humidity": 80, "feelslike_c": 7, "ruzgar": 12, "tema": "yagmur", "gunduz": True, "error": None}


class Anahtarlar(unittest.TestCase):
    def test_eski_ad_da_okunur(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "", "GPT_API_KEY": "eski"}):
            self.assertEqual(ayarlar.anahtar("OPENAI_API_KEY"), "eski")

    def test_eksik_anahtar_ekranda_adiyla_yazar(self):
        with mock.patch.dict(os.environ, {ad: "" for ad in ADLAR}):
            at = AppTest.from_file("app.py").run()
        self.assertFalse(at.exception)
        self.assertIn("Eksik API anahtarı: OPENAI_API_KEY, PINECONE_API_KEY", at.error[0].value)


def eslesme(ad, sira=None):
    return types.SimpleNamespace(metadata={"text": ad} | ({} if sira is None else {"sira": sira}))


class Oneriler(unittest.TestCase):
    def ara(self, *a):
        with mock.patch.object(vector_store, "load_embedding_model"), \
             mock.patch.object(vector_store, "get_pinecone_client") as pc:
            vector_store.search_by_weather.__wrapped__(*a)
        return pc.return_value.Index.return_value.query.call_args.kwargs

    def test_icecek_havaya_gore_suzulur(self):
        for derece, hava in ((-3, "soguk"), (31, "sicak"), (20, "ilik")):
            f = self.ara(f"Açık {derece} derece", "drinks", "Karışık (Önerilen)")["filter"]
            self.assertEqual(f, {"hava": {"$in": [hava]}})

    def test_secim_ve_istek(self):
        s, e = vector_store.suzgecler, lambda *a: {"etiket": {"$in": list(a)}}
        soguk = {"hava": {"$in": ["soguk"]}}
        self.assertEqual(s("drinks", "Yöresel", -3, ""), [{"$and": [e("Yöresel"), soguk]}, e("Yöresel")])
        self.assertEqual(s("drinks", "Soğuk", -3, ""), [e("Soğuk")])
        self.assertEqual(s("drinks", "", -3, "soğuk bir şey istiyorum"), [e("Soğuk")])
        self.assertEqual(s("drinks", "", -3, "Hava çok soğuk, ne izlesem?"), [soguk])
        self.assertEqual(s("movies", "Korku", 9, ""), [e("Korku")])
        self.assertEqual(s("movies", "Korku", 9, "Komedi öner"), [e("Komedi")])
        self.assertEqual(s("movies", "", 9, "Korku olmasın"), [None])
        self.assertEqual(s("movies", "", 9, "Türk komedisi"), [{"$and": [e("Yerli"), e("Komedi")]}, e("Yerli")])

    def test_bilinen_filmler_de_secilir(self):
        adlar = [m.metadata["text"] for m in vector_store.sec(
            [eslesme("yakın1", 9000), eslesme("yakın2"), eslesme("az", 8000), eslesme("çok", 3), eslesme("orta", 50)], 4)]
        self.assertEqual(adlar, ["yakın1", "çok", "orta", "az"])

    def yukle(self, sayilar):
        pc = mock.MagicMock()
        pc.Index.return_value.describe_index_stats.return_value.namespaces = {
            ad: types.SimpleNamespace(vector_count=n) for ad, n in sayilar.items()}
        model = mock.MagicMock()
        model.encode.side_effect = lambda metinler, **k: [[0.0]] * len(metinler)
        with mock.patch.object(vector_store, "get_pinecone_client", return_value=pc), \
             mock.patch.object(vector_store, "load_embedding_model", return_value=model), \
             mock.patch.object(vector_store.time, "sleep"):
            vector_store.initialize_vector_db()
        return pc.Index.return_value.upsert.call_args_list

    def test_hugging_face_yokken_repodaki_listeler_yuklenir(self):
        cagrilar = self.yukle({"movies": 5000, "drinks": 30})  # eski liste yenisinin yüklenmesini engellemez
        idler = [v["id"] for c in cagrilar for v in c.args[0]]
        self.assertEqual(len(idler), len(set(idler)))
        self.assertEqual(len(idler), len(vector_store.film_kayitlari()) + len(ICECEKLER))

    def test_dolu_veritabani_yeniden_yuklenmez(self):
        self.assertEqual(self.yukle({ad: 10 ** 6 for ad in vector_store.ALANLAR.values()}), [])


class Kartlar(unittest.TestCase):
    def film(self, *a):
        kayit = [types.SimpleNamespace(metadata=vector_store.film_kaydi("x", f"Film {i}", "Film", "Korku" if i < 20 else "Dram", "Bir özet.", sira=i)[2])
                 for i in range(60)]
        with mock.patch.object(vector_store, "load_embedding_model"), mock.patch.object(vector_store, "get_pinecone_client") as pc:
            sor = pc.return_value.Index.return_value.query
            sor.return_value.matches = kayit
            return vector_store.film_kartlari.__wrapped__(*a), [c.kwargs["filter"]["$and"] for c in sor.call_args_list]

    def test_turk_filmi_yabanci_film_ve_dizi(self):
        kartlar, sartlar = self.film("Yağmurlu", 9)
        self.assertEqual(sartlar, [[{"kart": True}, {"tip": "Film"}, {"yerli": True}], [{"kart": True}, {"tip": "Film"}, {"yerli": False}],
                                   [{"kart": True}, {"tip": "Dizi"}]])
        self.assertEqual(len({k["ad"] for k in kartlar}), 3)
        self.assertFalse(any("Korku" in k["etiket"] for k in kartlar))  # tür seçilmediyse yağmurda korku önerilmez
        yerli = self.film("Yağmurlu", 9, "Korku", True)
        self.assertTrue(all({"yerli": True} in s and {"etiket": {"$in": ["Korku"]}} in s for s in yerli[1]))
        self.assertTrue(all("Korku" in k["etiket"] for k in yerli[0]))

    def test_baska_oner_yenisini_getirir(self):
        adlar = [self.film("Yağmurlu", 9, "", False, t)[0][0]["ad"] for t in range(10)]
        self.assertEqual(len(set(adlar)), 10)
        gorulen = [i["id"] for t in range(4) for i in vector_store.icecek_kartlari(31, tur=t)]
        self.assertEqual(len(set(gorulen)), 12)

    def test_icecek_kartlari_cesitli_ve_havaya_uygun(self):
        for tur in range(8):
            for derece, hava in ((-3, "soguk"), (20, "ilik"), (33, "sicak")):
                k = vector_store.icecek_kartlari(derece, tur=tur)
                self.assertEqual(len(k), 3)
                self.assertTrue(all(hava in i["hava"] for i in k))
            self.assertTrue(all("Sıcak" in i["etiket"] or i["ad"] == "Boza" for i in vector_store.icecek_kartlari(-3, tur=tur)))
            self.assertTrue(all("Kahve" in i["etiket"] for i in vector_store.icecek_kartlari(33, "Kahve", tur)))

    def test_her_havanin_sahnesi_var(self):
        for _, tema in weather_set.KODLAR.values():
            for gunduz in (True, False):
                self.assertIn("9°C", gorunum.sahne(HAVA | {"tema": tema, "gunduz": gunduz}))
        self.assertIn("&lt;b&gt;", gorunum.sahne(HAVA | {"city": "<b>"}))


class Hava(unittest.TestCase):
    def yanit(self, kod=61, gunduz=1, dilim="Europe/Istanbul"):
        y = mock.Mock()
        y.json.return_value = {"timezone": dilim, "current": {"temperature_2m": 8.6, "apparent_temperature": 5.2, "relative_humidity_2m": 80,
                                                                "wind_speed_10m": 11.7, "weather_code": kod, "is_day": gunduz}}
        return y

    def sor(self, yer, **k):
        with mock.patch.object(weather_set.requests, "get", return_value=self.yanit(**k)) as get:
            return weather_set._hava.__wrapped__(yer), get.call_args

    def test_il_ilce_ve_koordinat(self):
        for yer, ad in (("İZMİR", "İzmir"), ("cankiri", "Çankırı"), ("Kadıköy, İstanbul", "Kadıköy, İstanbul"), ("urla", "Urla, İzmir"),
                        ("40.9912,29.0345", "Kadıköy, İstanbul")):
            w, cagri = self.sor(yer)
            self.assertEqual((w["city"], w["current_degree"], w["condition"], w["tema"]), (ad, 9, "Hafif yağmurlu", "yagmur"))
        self.assertEqual(cagri.kwargs["params"]["latitude"], 40.99)  # konum yuvarlanarak gider
        self.assertEqual(self.sor("38.35,26.13", dilim="Europe/Athens")[0]["city"], "Bulunduğun yer")
        self.assertEqual(self.sor("Van", kod=0, gunduz=0)[0]["condition"], "Açık")
        self.assertEqual(len({y[1] for y in weather_set.YERLER}), 81)

    def test_servis_yanit_vermezse(self):
        hata = weather_set.requests.ConnectionError()
        with mock.patch.object(weather_set.requests, "get", side_effect=hata), mock.patch.object(weather_set, "anahtar", return_value=None):
            self.assertIn("alınamadı", weather_set.get_weather_data("Sinop")["error"])
        yedek = mock.Mock()
        yedek.json.return_value = {"location": {"tz_id": "Europe/Istanbul"}, "current": {"temp_c": 1, "feelslike_c": -2, "humidity": 90,
                                   "wind_kph": 5, "is_day": 1, "condition": {"text": "Hafif karlı"}}}
        with mock.patch.object(weather_set.requests, "get", side_effect=[hata, hata, yedek]), \
             mock.patch.object(weather_set, "anahtar", return_value="k"):
            self.assertEqual(weather_set._hava.__wrapped__("Sinop")["tema"], "kar")


class Listeler(unittest.TestCase):
    def test_turler_turkce(self):
        t = vector_store.turkce_turler
        self.assertEqual(t(["crime drama film", "live-action/animated film"]), ["Animasyon", "Dram", "Suç"])
        self.assertEqual(t(["romantik komedi"]), ["Komedi", "Romantik"])
        self.assertEqual(t(["polis oyunu", "thrash metal"]), ["Polisiye"])
        izinli = {ad for ad, _ in turler.KURALLAR}
        with gzip.open(vector_store.FILM_DOSYASI, "rt", encoding="utf-8") as d:
            self.assertEqual({x for f in json.load(d) for x in f["tur"]} - izinli, set())

    def menu(self, anahtar):
        with mock.patch.object(vector_store, "initialize_vector_db", return_value="ready"):
            at = AppTest.from_file("app.py").run()
        return [s for s in at.selectbox(key=anahtar).options if not s.startswith("Karışık")]

    def test_menudeki_her_secenegin_karsiligi_var(self):
        icecek = {e for i in ICECEKLER for e in i["etiket"]}
        film = {e for _, _, k in vector_store.film_kayitlari() for e in k["etiket"]} - {"Yerli"}
        self.assertLessEqual(set(self.menu("sb_icecek")), icecek)
        self.assertEqual(set(self.menu("sb_film")), film)

    def test_film_listesi(self):
        filmler = {k: m for k, _, m in vector_store.film_kayitlari()}
        self.assertGreater(len(filmler), 15000)
        self.assertIn("Animasyon / Anime", filmler["Q174555"]["etiket"])  # Madagaskar
        self.assertGreater(sum(m["yerli"] for m in filmler.values()), 4800)
        self.assertFalse(filmler["Q7553692"]["yerli"])  # Prenses Sofia: Türk kanalında yayımlanan yabancı çizgi dizi

    def test_ozetler_yerinde(self):
        """Kısa önyazılar bir daha kaybolmasın: bilinenlerin çoğunda ve binlerce Türk yapımında Türkçe özet olmalı."""
        filmler = {k: m for k, _, m in vector_store.film_kayitlari()}
        ozetli = [m for m in filmler.values() if m["kart"]]
        self.assertGreater(len(ozetli), 21000)
        self.assertGreater(sum(m["yerli"] for m in ozetli), 3900)
        self.assertGreater(sum(m["kart"] for m in list(filmler.values())[:600]), 400)
        for m in ozetli:
            self.assertTrue(30 <= len(m["ozet"]) <= 300, m["ad"])
            self.assertIn(m["ozet"], m["text"])
        elle = json.loads(vector_store.ELLE_OZET.read_text(encoding="utf-8"))
        self.assertLessEqual(set(elle), set(filmler))

    def test_arastirma_ozetleri_kaynakli(self):
        """Araştırılan özet kartta görünür ve hangi sayfadan yazıldığı bellidir."""
        with gzip.open(vector_store.ARASTIRMA, "rt", encoding="utf-8") as d:
            arastirma = json.load(d)
        filmler = {k: m for k, _, m in vector_store.film_kayitlari()}
        self.assertLessEqual(set(arastirma), set(filmler))
        for kimlik, (ozet, kaynak) in arastirma.items():
            self.assertEqual(filmler[kimlik]["ozet"], ozet)
            self.assertTrue(ozet, kimlik)  # eski özet yerine yenisi yazılmadan kaldırılmasın
            self.assertTrue(kaynak == "web" or kaynak.startswith(("en:", "http")), kimlik)
        kart = gorunum.film_karti(vector_store.film_kaydi("x", "Ad", "Film", "Dram", "Bir özet.", kaynak="en:Some Film")[2])
        self.assertIn("https://en.wikipedia.org/wiki/Some_Film", kart)
        self.assertNotIn("<script", gorunum.film_karti({**filmler["Q174555"], "kaynak": 'http://x/"><script>'}))

    def test_icecekler_tam(self):
        self.assertEqual(len({i["id"] for i in ICECEKLER}), len(ICECEKLER))
        for i in ICECEKLER:
            self.assertTrue(i["hava"] and set(i["hava"]) <= {"soguk", "ilik", "sicak"}, i["ad"])
            self.assertIn(i["etiket"][0], ("Sıcak", "Soğuk"))
            if i["id"].startswith(("yore_", "dunya_")):
                self.assertTrue(i["kaynak"].startswith("https://"), i["ad"])


class Akis(unittest.TestCase):
    def setUp(self):
        film = vector_store.film_kaydi("x", "Paddington 2", "Film", "Aile", "Kibar bir ayı hapse düşer.", sayfa="Paddington 2")[2]
        for nesne, ad, deger in ((vector_store, "initialize_vector_db", "ready"), (vector_store, "film_kartlari", [film]),
                                 (vector_store, "search_by_weather", "• Paddington 2"), (weather_set, "get_weather_data", HAVA),
                                 (ai_assistant, "extract_city_request", None), (ai_assistant, "get_chat_response", "Sahlep iç.")):
            p = mock.patch.object(nesne, ad, return_value=deger)
            setattr(self, ad, p.start())
            self.addCleanup(p.stop)

    def ekran(self, at):
        self.assertFalse(at.exception)
        return "\n".join(m.value for m in at.markdown)

    def test_sehir_yazinca_hava_kart_ve_sohbet_gelir(self):
        at = AppTest.from_file("app.py").run()
        self.assertIn("konumunu soracak", self.ekran(at))
        self.get_weather_data.assert_not_called()
        at.text_input[0].set_value("İzmir").run()
        for yazi in ("9°C", "Kibar bir ayı hapse düşer.", "Sahlep iç."):
            self.assertIn(yazi, self.ekran(at))
        at.chat_input[0].set_value("Film öner").run()
        self.assertFalse(at.exception)
        self.assertIn("💬 Film öner", [b.label for b in at.run().button])
        baska = AppTest.from_file("app.py").run()
        self.assertNotIn("💬 Film öner", [b.label for b in baska.button])

    def test_tarayici_konumu_ile_acilir(self):
        with mock.patch.object(web_connection, "streamlit_js_eval", return_value={"konum": "40.99,29.03"}):
            at = AppTest.from_file("app.py").run()
        self.assertIn("9°C", self.ekran(at))
        self.get_weather_data.assert_called_with("40.99,29.03")

    def test_izin_verilmezse_sehir_istenir(self):
        with mock.patch.object(web_connection, "streamlit_js_eval", return_value={"hata": 1}):
            at = AppTest.from_file("app.py").run()
        self.assertIn("Konum izni verilmedi", at.info[0].value)

    def test_hava_servisi_dusunce_son_hava_kalir(self):
        at = AppTest.from_file("app.py").run()
        at.text_input[0].set_value("İzmir").run()
        self.get_weather_data.return_value = {"error": "Hava durumu şu an alınamadı."}
        at.run()
        self.assertIn("alınamadı", at.error[0].value)
        self.assertIn("9°C", self.ekran(at))

    def test_secim_degisince_yorum_yenilenir_sohbet_silinmez(self):
        at = AppTest.from_file("app.py").run()
        at.text_input[0].set_value("İzmir").run()
        at.selectbox(key="sb_film").set_value("Komedi").run()
        self.assertEqual(self.get_chat_response.call_count, 2)
        at.chat_input[0].set_value("Film öner").run()
        at.selectbox(key="sb_film").set_value("Dram").run()
        self.assertEqual(self.get_chat_response.call_count, 3)
        self.assertIn("Film öner", self.ekran(at))


if __name__ == "__main__":
    unittest.main()
