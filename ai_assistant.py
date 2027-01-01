import json
from functools import lru_cache

from openai import OpenAI

from ayarlar import anahtar


@lru_cache(maxsize=1)
def get_client():
    # İçe aktarırken değil ilk kullanımda kurulur; yoksa anahtar eksikken uygulama açılamaz.
    return OpenAI(api_key=anahtar("OPENAI_API_KEY"))

def extract_city_request(user_input):
    """
    Kullanıcı mesajından şehir ismini çeker.
    """
    system_msg = """
    GÖREV: Kullanıcı mesajındaki lokasyon ismini bul.
    KURALLAR: Sadece il veya ilçe ismini yalın halde ver. Yoksa null ver.
    ÇIKTI JSON: {"city": "ŞehirAdı"}
    """
    try:
        response = get_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": system_msg}, {"role": "user", "content": user_input}],
            response_format={"type": "json_object"},
            temperature=0
        )
        return json.loads(response.choices[0].message.content).get("city")
    except Exception as e:
        print("Şehir algılama hatası:", e)
        return None

def get_chat_response(messages_history, weather_info, movie_data, drink_data, user_preferences="", acilis=False):
    """
    acilis: Öneri kartlarının altındaki ilk yorum. Kartlarda özet zaten vardır; burada neden uydukları söylenir.
    user_preferences: Kullanıcının selectbox'tan seçtiği kategori ve içecek türü.
    """
    
    system_message = f"""
    Sen VibeWeather asistanısın.
    
    MEVCUT DURUM:
    📍 Konum: {weather_info['city']}
    🌡️ Hava: {weather_info['current_degree']}°C, {weather_info['condition']}
    
    KULLANICI TERCİHLERİ:
    {user_preferences}
    *(Kullanıcı aksi bir şey demedikçe bu tercihleri uygula)*
    
    VERİTABANI ÖNERİLERİ:
    🎬 Filmler: {movie_data}
    🥤 İçecekler: {drink_data}
    
    ⚠️ KESİN KURALLAR (GUARDRAILS):
    1. SADECE Film/Dizi, İçecek ve Hava Durumu konuş. Başka konuları (siyaset, spor vb.) nazikçe reddet.
    2. Önerilerini VERİTABANI ÖNERİLERİ listesinden seç. Konusunu kesin bilmediğin yapımın konusunu uydurma; türünü ve yılını söylemen yeter.
       Listede özeti olan her yapımı, özetini kendi cümlenle kısaca anlatarak öner; özeti atlama. Sonunu açık etme. İngilizce özeti Türkçeye çevir.
    3. İçecekler için sağlık faydası iddia etme.
    
    📝 CEVAP FORMATI VE STİLİ (ÖNEMLİ):
    - **Ton:** Samimi, enerjik ve emojili olsun.
    - **Uzunluk:** Cevapları çok kısa kesip atma. Önerdiğin filmin konusuna veya içeceğin tadına kısaca değinerek cevabı biraz zenginleştir (Normalden %5-10 daha detaylı).
    - **YAPI (ÇOK ÖNEMLİ):** - Önce hava durumuna dair kısa bir yorum yap.
      - Sonra **FİLM** önerini bir paragrafta anlat.
      - Daha sonra **İÇECEK** önerini TAMAMEN AYRI bir paragrafta anlat.
      - (Film ve İçeceği aynı paragrafın içine sıkıştırma).
    - Cevabı mutlaka bir soruyla bitir (Örn: "Nasıl, beğendin mi?").
    """

    if acilis:
        system_message += """
    BU MESAJ İÇİN: Kullanıcı yukarıdaki film ve içecekleri kartlarda görüyor. Hepsini yeniden sıralama.
    Bu havaya en çok yakışan bir yapımı ve bir içeceği seç; her biri için neden uyduğunu anlatan iki cümlelik kişisel bir yorum yaz.
    Toplam 90 kelimeyi geçme.
    """

    full_messages = [{"role": "system", "content": system_message}] + messages_history

    try:
        response = get_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=full_messages,
            temperature=0.75 # Yaratıcılığı çok az artırdım ki daha detaylı konuşsun
        )
        return response.choices[0].message.content
    except Exception as e:
        print("Yanıt üretme hatası:", e)
        return "Bağlantıda küçük bir sorun oldu, ama modumuz yerinde! Tekrar dener misin?"