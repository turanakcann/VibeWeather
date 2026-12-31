"""Uygulamayı sahte servislerle açar: ağa çıkmaz, anahtar ve model indirmesi gerektirmez."""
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
import weather_set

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


class Oneriler(unittest.TestCase):
    def ara(self, sorgu):
        model = mock.MagicMock()
        with mock.patch.object(vector_store, "load_embedding_model", return_value=model), \
             mock.patch.object(vector_store, "get_pinecone_client"):
            vector_store.search_by_weather.__wrapped__(sorgu, "drinks")
        return model.encode.call_args[0][0]

    def test_icecek_sicakliga_gore_aranir(self):
        # Tercihler sorgunun sonuna eklenince sıcaklık okunmuyor, her hava 20 derece sayılıyordu.
        son = "derece Tercih: Karışık (Önerilen), İçecek: Karışık (Önerilen)"
        self.assertTrue(self.ara(f"Karlı -3 {son}").startswith("sıcak içecek"))
        self.assertTrue(self.ara(f"Güneşli 31 {son}").startswith("soğuk içecek"))
        self.assertTrue(self.ara(f"Açık 20 {son}").startswith("Açık"))

    def test_hugging_face_yokken_ozel_liste_yuklenir(self):
        pc = mock.MagicMock()
        pc.Index.return_value.describe_index_stats.return_value.namespaces = {}
        with mock.patch.object(vector_store, "get_pinecone_client", return_value=pc), \
             mock.patch.object(vector_store, "load_embedding_model"), \
             mock.patch.object(vector_store.time, "sleep"):
            vector_store.initialize_vector_db()
        yuklenen = [c.kwargs["namespace"] for c in pc.Index.return_value.upsert.call_args_list]
        self.assertEqual(yuklenen, ["movies", "drinks"])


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
