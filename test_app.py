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
import vector_store
import turler
import weather_set
from icecekler import ICECEKLER

HAVA = {"city": "İzmir", "country": "Türkiye", "current_degree": 9, "condition": "Yağmurlu",
        "humidity": 80, "feelslike_c": 7, "error": None}


class Anahtarlar(unittest.TestCase):
    def test_eski_ad_da_okunur(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "", "GPT_API_KEY": "eski"}):
            self.assertEqual(ayarlar.anahtar("OPENAI_API_KEY"), "eski")

    def test_eksik_anahtar_ekranda_adiyla_yazar(self):
        with mock.patch.dict(os.environ, {ad: "" for ad in ADLAR}):
            at = AppTest.from_file("app.py").run()
        self.assertFalse(at.exception)
        self.assertIn("OPENAI_API_KEY, WEATHER_API_KEY, PINECONE_API_KEY", at.error[0].value)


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
        self.assertEqual(self.yukle({"movies-3": 10 ** 6, "drinks-3": 10 ** 6}), [])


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
        self.assertGreater(sum("Yerli" in m["etiket"] for m in filmler.values()), 4500)

    def test_icecekler_tam(self):
        self.assertEqual(len({i["id"] for i in ICECEKLER}), len(ICECEKLER))
        for i in ICECEKLER:
            self.assertTrue(i["hava"] and set(i["hava"]) <= {"soguk", "ilik", "sicak"}, i["ad"])
            self.assertIn(i["etiket"][0], ("Sıcak", "Soğuk"))
            if i["id"].startswith(("yore_", "dunya_")):
                self.assertTrue(i["kaynak"].startswith("https://"), i["ad"])


class Akis(unittest.TestCase):
    def test_sehir_yazinca_kart_ve_sohbet_gelir(self):
        with mock.patch.object(vector_store, "initialize_vector_db", return_value="ready"), \
             mock.patch.object(vector_store, "search_by_weather", return_value="• Paddington 2"), \
             mock.patch.object(weather_set, "get_weather_data", return_value=HAVA), \
             mock.patch.object(ai_assistant, "extract_city_request", return_value=None), \
             mock.patch.object(ai_assistant, "get_chat_response", return_value="Sahlep iç."):
            at = AppTest.from_file("app.py").run()
            at.text_input[0].set_value("İzmir").run()
            self.assertTrue(any("9°C" in m.value for m in at.markdown))
            at.chat_input[0].set_value("Film öner").run()
            self.assertFalse(at.exception)
            self.assertIn("Sahlep iç.", [m.value for m in at.markdown])
            self.assertIn("💬 Film öner", [b.label for b in at.run().button])
            baska = AppTest.from_file("app.py").run()
            self.assertNotIn("💬 Film öner", [b.label for b in baska.button])


if __name__ == "__main__":
    unittest.main()
