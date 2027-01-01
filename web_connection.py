"""Kullanıcının yeri: tarayıcıdan izinle alınır, istenirse elle yazılır."""
import streamlit as st
from streamlit_js_eval import streamlit_js_eval

# Kütüphanenin get_geolocation'ı izin reddedilince hiç yanıt vermiyor ve sayfa sonsuza dek bekliyordu.
KONUM_JS = """new Promise(r => navigator.geolocation
  ? navigator.geolocation.getCurrentPosition(
      k => r({konum: k.coords.latitude + ',' + k.coords.longitude}),
      h => r({hata: h.code}),
      {timeout: 15000, maximumAge: 600000})
  : r({hata: 2}))"""
HATALAR = {1: "Konum izni verilmedi. Şehrini yazman yeter; istersen izni tarayıcının adres çubuğundan açabilirsin.",
           2: "Konumun bulunamadı. Şehrini yazarak devam edebilirsin.",
           3: "Konum zamanında gelmedi. Yeniden dene veya şehrini yaz."}


def _yazildi():
    if yer := st.session_state.sehir.strip():
        st.session_state.konum = yer
        st.session_state.konum_iste = False


def _konum_istendi():
    st.session_state.konum_iste = True
    st.session_state.konum_sayaci += 1  # bileşen aynı anahtarla eski yanıtı geri verir
    st.session_state.sehir = ""


def konum_al():
    """Sayfa ilk açıldığında konumu kendisi ister. Yer değişince st.session_state.konum güncellenir."""
    durum = st.session_state
    durum.setdefault("konum", None)
    durum.setdefault("konum_iste", True)
    durum.setdefault("konum_sayaci", 0)

    sol, sag = st.columns([3, 1])
    sol.text_input("Şehir", key="sehir", on_change=_yazildi, label_visibility="collapsed",
                   placeholder="Başka bir yer yaz: Kadıköy, İzmir, Van")
    sag.button("📍 Konumum", on_click=_konum_istendi, use_container_width=True, help="Havayı bulunduğun yere göre göster")

    if durum.konum_iste:
        yanit = streamlit_js_eval(js_expressions=KONUM_JS, key=f"konum_{durum.konum_sayaci}")
        if yanit and yanit.get("konum"):
            durum.konum, durum.konum_iste = yanit["konum"], False
        elif yanit:
            st.info(HATALAR.get(yanit.get("hata"), HATALAR[2]))
        else:
            return True
    return False
