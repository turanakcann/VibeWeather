# app.py

import streamlit as st

import ai_assistant
import gorunum
import vector_store
import weather_set
import web_connection
from ayarlar import eksik_anahtarlar

FILM_TURLERI = ["Karışık (Önerilen)", *vector_store.FILM_TURLERI]
ICECEKLER = ["Karışık (Önerilen)", "Sıcak", "Soğuk", "Kahve", "Çay", "Meyveli", "Alkolsüz Kokteyl", "Yöresel"]


def yan_menu():
    with st.sidebar:
        st.header("⚙️ Tercihler")
        film = st.selectbox("🎬 Film ve dizi türü", FILM_TURLERI, key="sb_film")
        yerli = st.toggle("🇹🇷 Yalnızca Türk yapımları", key="sb_yerli")
        icecek = st.selectbox("🥤 İçecek", ICECEKLER, key="sb_icecek")

        st.markdown("---")
        st.header("🗂️ Geçmiş")
        # Yalnızca bu ziyaretçinin oturumunda durur; ortak dosyada tutulsa herkes ötekilerin sohbetini görürdü.
        gecmis = st.session_state.setdefault("gecmis", [])
        for i, (req, res) in reversed(list(enumerate(gecmis))[-10:]):
            btn_label = req[:22] + "..." if len(req) > 22 else req
            if st.button(f"💬 {btn_label}", key=f"hist_{i}", use_container_width=True):
                st.session_state.messages = [{"role": "user", "content": req}, {"role": "assistant", "content": res}]
                st.rerun()
        if not gecmis:
            st.caption("Henüz geçmiş yok.")
        elif st.button("🗑️ Sohbeti temizle", use_container_width=True):
            st.session_state.messages = []
            st.session_state.gecmis = []
            st.rerun()

        st.markdown("---")
        st.caption("Hava: [Open-Meteo](https://open-meteo.com) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). "
                   "Film ve diziler: [Wikidata](https://www.wikidata.org) (CC0). Özetler: [Vikipedi](https://tr.wikipedia.org) yazarları, kısaltılarak; bir bölümü yapay zekâ ile Türkçe yazıldı "
                   "([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.tr)).")
    return film, yerli, icecek


def veritabanini_hazirla():
    if "db_ready" in st.session_state:
        return
    with st.spinner("Film listesi hazırlanıyor. İlk açılışta birkaç dakika sürebilir..."):
        try:
            vector_store.initialize_vector_db()
        except Exception as e:
            print("Veritabanı hatası:", e)
            st.error("Film listesi hazırlanamadı. PINECONE_API_KEY değerini ve internet bağlantını denetle.")
            st.stop()
    st.session_state.db_ready = True


def guncel_hava(konum):
    """Her çalışmada sorulur; yanıt 10 dakika önbellekte kalır. Servis anlık düşerse son bilinen hava durur."""
    w = weather_set.get_weather_data(konum)
    son = st.session_state.get("son_hava")
    if w.get("error"):
        st.error(w["error"])
        if not son:
            return None
        st.session_state.konum, w = son
    st.session_state.son_hava = (st.session_state.konum, w)
    return w


def secki(w, film_secim, yerli, icecek_secim):
    """Öneri kartları. Özetler listeden gelir; yapay zekâ yanıt vermese de ekranda kalır."""
    tur = st.session_state.setdefault("tur", 0)
    filmler = vector_store.film_kartlari(w["condition"], w["current_degree"], film_secim, yerli, tur)
    icecekler = vector_store.icecek_kartlari(w["current_degree"], icecek_secim, tur)

    baslik, dugme = st.columns([3, 1], vertical_alignment="bottom")
    baslik.subheader("Bu havada izle")
    if dugme.button("🎲 Başka öner", use_container_width=True):
        st.session_state.tur += 1
        st.rerun()
    if filmler:
        st.markdown(gorunum.kartlar(map(gorunum.film_karti, filmler)), unsafe_allow_html=True)
    else:
        st.info("Bu seçimle film bulamadım. Yan menüden türü değiştir.")
    st.subheader("Yanında iç")
    st.markdown(gorunum.kartlar(map(gorunum.icecek_karti, icecekler)), unsafe_allow_html=True)
    return filmler, icecekler


def main():
    st.set_page_config(page_title="VibeWeather", page_icon="🦆", layout="centered")

    eksik = eksik_anahtarlar()
    if eksik:
        st.error("Eksik API anahtarı: " + ", ".join(eksik))
        st.info("`.env.example` dosyasını `.env` adıyla kopyala, anahtarları doldur ve uygulamayı yeniden başlat. "
                "Streamlit Cloud'da aynı adları **Settings > Secrets** bölümüne ekle.")
        st.stop()

    film_secim, yerli, icecek_secim = yan_menu()
    st.session_state.setdefault("messages", [])

    st.markdown(gorunum.STIL + "<h1 style='text-align:center;color:#ff6b35;padding-bottom:0'>VibeWeather 🦆</h1>"
                "<p style='text-align:center;opacity:.8'>Ne izlerken ne içersin?</p>", unsafe_allow_html=True)
    soruluyor = web_connection.konum_al()
    w = guncel_hava(st.session_state.konum) if st.session_state.konum else None
    if not w:
        st.markdown(gorunum.bekleme(soruluyor), unsafe_allow_html=True)
        return
    # Hava önce görünür; film listesinin ilk yüklenmesi onu bekletmez.
    st.markdown(gorunum.sahne(w), unsafe_allow_html=True)

    veritabanini_hazirla()
    filmler, icecekler = secki(w, film_secim, yerli, icecek_secim)

    st.subheader("💬 Sohbet")
    mesajlar = st.session_state.messages
    tercih = f"Tür: {film_secim}, İçecek: {icecek_secim}" + (", yalnızca Türk yapımı" if yerli else "")
    # Kartlar değişince ilk yorum da yenilenir; kullanıcı sohbete başladıysa yazdıklarına dokunulmaz.
    anahtar = (w["city"], w["condition"], film_secim, yerli, icecek_secim, st.session_state.tur)
    if st.session_state.get("yorum_anahtari") != anahtar and not any(m["role"] == "user" for m in mesajlar):
        with st.spinner("Yazıyor..."):
            yorum = ai_assistant.get_chat_response([], w, "\n".join("• " + f["text"] for f in filmler),
                                                   "\n".join(f"• {i['ad']}: {i['aciklama']}" for i in icecekler), tercih, acilis=True)
        mesajlar[:] = [{"role": "assistant", "content": yorum}]
    st.session_state.yorum_anahtari = anahtar

    konusma = st.container()
    for msg in mesajlar:
        konusma.chat_message(msg["role"]).markdown(msg["content"])

    # Kutu bir kabın içinde: sayfanın altına sabitlenseydi Streamlit açılışta oraya kayar, hava durumu görünmezdi.
    if prompt := st.container().chat_input("Film, içecek veya başka bir şehir sor"):
        mesajlar.append({"role": "user", "content": prompt})
        konusma.chat_message("user").markdown(prompt)

        yer_degisti = False
        if yeni_yer := ai_assistant.extract_city_request(prompt):
            yeni = weather_set.get_weather_data(yeni_yer)
            if not yeni.get("error"):
                w, yer_degisti = yeni, True
                st.session_state.konum, st.session_state.konum_iste = yeni_yer, False

        sorgu = f"{w['condition']} {w['current_degree']} derece {prompt}"
        istek = f"{prompt} türk yapımı" if yerli else prompt
        filmler = vector_store.search_by_weather(sorgu, "movies", film_secim, istek)
        icecekler = vector_store.search_by_weather(sorgu, "drinks", icecek_secim, prompt)
        with konusma.chat_message("assistant"), st.spinner("Yazıyor..."):
            yanit = ai_assistant.get_chat_response(mesajlar, w, filmler, icecekler, tercih)
            st.markdown(yanit)
        mesajlar.append({"role": "assistant", "content": yanit})
        st.session_state.gecmis.append((prompt, yanit))
        if yer_degisti:
            st.rerun()


if __name__ == '__main__':
    main()
