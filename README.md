# 🌤️ VibeWeather - Mood & Weather Assistant

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://vibeweather.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![OpenAI](https://img.shields.io/badge/AI-OpenAI%20GPT--4o-green)
![Pinecone](https://img.shields.io/badge/Vector%20DB-Pinecone-orange)

**VibeWeather**, bulunduğunuz konumun hava durumuna ve atmosferine göre size en uygun **film** ve **içecek** önerilerini sunan, RAG (Retrieval-Augmented Generation) tabanlı akıllı bir yaşam tarzı asistanıdır.

---

## 🎯 Ne İşe Yarar?

"Bugün hava çok kasvetli, ne izlesem?" veya "Bu sıcakta ne içilir?" derdine son!

VibeWeather:
1.  **Konumunuzu Algılar:** GPS üzerinden veya manuel girdiğiniz İl/İlçe bilgisini (Örn: *Torbalı, İzmir*) alır.
2.  **Hava Durumunu Analiz Eder:** WeatherAPI ile anlık sıcaklık ve hava koşullarını çeker.
3.  **Vektörel Arama Yapar (RAG):** Havanın "moduna" (Örn: Soğuk, Yağmurlu, Melankolik) en uygun filmleri ve içecekleri Pinecone vektör veritabanından anlamsal olarak arar.
4.  **Kişiselleştirilmiş Öneri Sunar:** GPT-4o-mini, bulduğu verileri yorumlayarak size samimi bir dille nokta atışı öneriler yapar.

---

## 🚀 Temel Özellikler

* **📍 Hassas Konum Tespiti:** Sadece illeri değil, ilçeleri de tanır (Örn: *Kadıköy, İstanbul*).
* **🕵️‍♂️ Akıllı Dedektif (Agent):** Sohbet sırasında *"Peki Antalya'da durum ne?"* dediğinizde, yapay zeka bunu algılar ve arka planda konumu ve önerileri otomatik günceller.
* **☁️ Bulut Tabanlı RAG:** Film ve içecek veritabanı Pinecone üzerinde tutulur (Serverless), bu sayede hızlı ve akıllı eşleşme sağlanır.
* **🧠 Semantik Arama:** Sadece kelime eşleşmesi değil, anlam eşleşmesi yapar. *"İçimi ısıtacak bir şey"* dediğinizde kahve veya çay önerir.
* **🎨 Modern Arayüz:** Streamlit ile geliştirilmiş, kullanıcı dostu ve şık tasarım.

---

## 🛠️ Kullanılan Teknolojiler

* **Frontend:** [Streamlit](https://streamlit.io/)
* **LLM (Yapay Zeka):** OpenAI GPT-4o-mini
* **Vector Database:** [Pinecone](https://www.pinecone.io/)
* **Embedding Model:** `paraphrase-multilingual-MiniLM-L12-v2` (Sentence Transformers)
* **Weather Data:** [WeatherAPI](https://www.weatherapi.com/)
* **Data Source:** [Wikidata](https://www.wikidata.org) (CC0, yaklaşık 23 bin film ve dizi, 5 bini Türk yapımı, `veri/filmler.json.gz`), [gamzeyy/film_data](https://huggingface.co/datasets/gamzeyy/film_data) (Hugging Face) ve kaynaklı Türkçe içecek listesi (`icecekler.py`)

---

## ⚙️ Kurulum ve Çalıştırma

Python 3.11 veya üstü gerekir. Projeyi kendi bilgisayarınızda çalıştırmak için adımları takip edin:

1.  **Repoyu Klonlayın:**
    ```bash
    git clone https://github.com/turanakcann/VibeWeather.git
    cd VibeWeather
    ```

2.  **Sanal Ortam Kurun ve Kütüphaneleri Yükleyin:**
    ```bash
    python -m venv venv
    venv\Scripts\activate          # Windows
    source venv/bin/activate       # macOS / Linux
    pip install -r requirements.txt
    ```

3.  **Environment (.env) Dosyasını Oluşturun:**
    `.env.example` dosyasını `.env` adıyla kopyalayın ve anahtarları doldurun:

    | Anahtar | Nereden alınır |
    |---|---|
    | `OPENAI_API_KEY` | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) (ücretli) |
    | `WEATHER_API_KEY` | [weatherapi.com](https://www.weatherapi.com/) |
    | `PINECONE_API_KEY` | [app.pinecone.io](https://app.pinecone.io/) |

4.  **Uygulamayı Başlatın:**
    ```bash
    streamlit run app.py
    ```
    İlk açılışta dil modeli iner ve film veritabanı Pinecone'a yüklenir; bu birkaç dakika sürebilir. Sonraki açılışlarda beklenmez. Film listesi Wikidata'dan gelir, ek anahtar istemez; yenilemek için `python veri/film_cek.py` çalıştırıp `vector_store.py` içindeki `ALANLAR` sayısını artırın.

5.  **Testler (isteğe bağlı, anahtar gerekmez):**
    ```bash
    python -m unittest
    ```

**Streamlit Cloud'da yayınlamak için** aynı üç anahtarı uygulamanın **Settings > Secrets** bölümüne ekleyin.

---

## 📸 Ekran Görüntüleri

**
<img width="1875" height="818" alt="vibeWeather1" src="https://github.com/user-attachments/assets/c8f0954d-efe7-4ebd-8ce5-9ed91ae4d693" />
<img width="1875" height="812" alt="vibeWeather2" src="https://github.com/user-attachments/assets/657e3063-526f-43c1-a45f-3f1137b3e56e" />
<img width="1872" height="802" alt="vibeWeather3" src="https://github.com/user-attachments/assets/9ad85e02-10b1-4b74-91dd-21dad9c4167a" />
<img width="1130" height="928" alt="vibeWeather4" src="https://github.com/user-attachments/assets/b8ecdb20-d9d6-4ec9-9121-c709f3939169" />

---

## 🤝 Katkıda Bulunma

1.  Fork'layın.
2.  Yeni bir branch oluşturun (`git checkout -b ozellik/YeniOzellik`).
3.  Değişikliklerinizi commit'leyin (`git commit -m 'Yeni özellik eklendi'`).
4.  Branch'inizi push'layın (`git push origin ozellik/YeniOzellik`).
5.  Pull Request oluşturun.

---

## 📞 İletişim

**Geliştirici:** Turan Akcan  
📧 **E-posta:** [turannakcan@gmail.com](mailto:turannakcan@gmail.com)  
GitHub: [@turanakcann](https://github.com/turanakcann)
