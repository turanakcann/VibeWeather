"""Hava sahnesi, sayfadaki yağış ve öneri kartlarının görünümü. Yalnızca HTML ve CSS üretir."""
import base64
import random
from html import escape
from urllib.parse import quote

# (sahne, gündüz mü) -> gökyüzünün üç rengi. Açık gündüz, uygulamanın turuncu-pembe imzasıdır.
GOKLER = {
    ("acik", True): ("#ff6a2b", "#f5425f", "#c41f6b"), ("acik", False): ("#17123f", "#472472", "#a5286f"),
    ("bulut", True): ("#4c5f99", "#85609f", "#bf5f7d"), ("bulut", False): ("#1c2147", "#3d3266", "#70396c"),
    ("yagmur", True): ("#2c4272", "#52498a", "#943f76"), ("yagmur", False): ("#121a38", "#2c2a58", "#5f2c5c"),
    ("kar", True): ("#3a68a6", "#6c70b4", "#a85d90"), ("kar", False): ("#16264d", "#38407a", "#6f4479"),
    ("sis", True): ("#4f5f72", "#716f8b", "#8f6882"), ("sis", False): ("#1f2836", "#3c3c55", "#5a4159"),
    ("firtina", True): ("#1d1b40", "#402d66", "#7c2960"), ("firtina", False): ("#0f0e26", "#2a1d4b", "#5a1f4f"),
}

ORDEK = ('<path d="M14 62c-10-2-12-16-4-22 8 8 20 9 30 7 4-1 6-4 6-8 12 2 46-2 48 20 1 18-18 29-42 29-20 0-35-9-38-26z" fill="#ffc933"/>'
         '<path d="M22 60c6 14 24 17 38 10-4-10-14-14-38-10z" fill="#f4ad16"/>'
         '<circle cx="76" cy="30" r="21" fill="#ffc933"/><path d="M94 27c9-3 18-1 20 4-4 6-14 8-21 5z" fill="#ff7a2f"/>')
GOZ = '<circle cx="82" cy="25" r="3.2" fill="#3a2410"/>'


def _ordek(tema, gunduz, derece):
    """Ördek havaya göre giyinir: gözlük, şemsiye, bere, uyku başlığı."""
    if tema in ("yagmur", "firtina"):
        ek = ('<path d="M50 40V-26" stroke="#fff" stroke-width="3" stroke-linecap="round"/>'
              '<path d="M4-18C8-50 92-50 98-18 88-26 78-26 70-18 60-27 42-27 33-18 24-26 14-26 4-18z" fill="#ff5d73"/>'
              '<path d="M33-18C36-34 44-44 51-45c8 2 16 11 19 27C60-27 42-27 33-18z" fill="#fff" fill-opacity=".55"/>')
        return ORDEK + GOZ + ek
    if tema == "kar" or derece <= 5:
        return (ORDEK + GOZ + '<path d="M57 20C58 2 92-2 96 18 84 12 68 13 57 20z" fill="#e8385a"/><circle cx="76" cy="2" r="6" fill="#fff"/>'
                '<path d="M56 21c10-8 30-10 41-3l-1 5c-12-6-28-4-38 3z" fill="#fff"/>'
                '<path d="M58 44c10 8 26 8 36 1l1 7c-12 7-28 7-38 0z" fill="#e8385a"/><path d="M62 50l-4 20 9 1 3-19z" fill="#c92a4b"/>')
    if not gunduz:
        return (ORDEK + '<path d="M78 26q4 4 8 0" stroke="#3a2410" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
                '<path d="M57 20C62-2 84-4 94 14 78 8 68 12 57 20z" fill="#6f7be8"/><path d="M62 10C50 2 40 8 38 22c8-6 16-6 21-4z" fill="#5a66d6"/><circle cx="38" cy="24" r="5" fill="#fff"/>')
    if tema == "acik":
        return ORDEK + '<path d="M66 20h32v4c0 8-13 8-14 1h-3c-1 8-15 7-15-1z" fill="#2a1430"/><path d="M66 21l-10-3" stroke="#2a1430" stroke-width="3"/>'
    return ORDEK + GOZ


def _bulut(x, y, olcek, saydam, sure):
    return (f'<g transform="translate({x} {y}) scale({olcek})"><path class="bulut" style="animation-duration:{sure}s" fill="#fff" fill-opacity="{saydam}" '
            'd="M20 50C4 50 0 30 16 26 16 8 42 2 52 18 66 6 90 16 86 34c16 0 16 16 2 16z"/></g>')


def _svg(ic, kutu, css=""):
    yazi = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {kutu}" preserveAspectRatio="xMaxYMax slice"><style>{css}'
            '@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>' + ic + '</svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(yazi.encode()).decode()


def sahne_resmi(tema, gunduz, derece):
    rnd = random.Random(7)
    sayi = lambda a, b: round(rnd.uniform(a, b), 1)  # noqa: E731
    gok = GOKLER[tema, gunduz]
    p = [f'<defs><linearGradient id="g" x1="0" y1="0" x2=".7" y2="1"><stop stop-color="{gok[0]}"/><stop offset=".55" stop-color="{gok[1]}"/>'
         f'<stop offset="1" stop-color="{gok[2]}"/></linearGradient><filter id="b" x="-10%" y="-150%" width="120%" height="400%"><feGaussianBlur stdDeviation="16"/></filter></defs><rect width="720" height="320" fill="url(#g)"/>']
    if tema == "acik" and gunduz:
        isin = "".join(f'<path d="M-9-62L0-104 9-62z" transform="rotate({a})"/>' for a in range(0, 360, 30))
        p.append(f'<g transform="translate(590 112)"><g class="don" fill="#ffd76a" fill-opacity=".75">{isin}</g><circle r="50" fill="#ffe08a"/></g>')
    if not gunduz and tema in ("acik", "bulut"):
        p += [f'<circle class="yildiz" style="animation-delay:-{sayi(0, 4)}s" cx="{sayi(10, 710)}" cy="{sayi(8, 190)}" r="{sayi(.8, 2.1)}" fill="#fff"/>' for _ in range(46)]
        p.append('<path d="M612 40a44 44 0 1 0 34 70 36 36 0 0 1-34-70z" fill="#ffeebc"/>')
    if tema != "acik":
        s = .34 if gunduz else .2
        p += [_bulut(440, 22, 1.9, s, 17), _bulut(300, 54, 1.25, s * .8, 23), _bulut(590, 84, 1.3, s, 19)]
    if tema == "firtina":
        p.append('<rect class="cak" width="720" height="320" fill="#fff"/><path class="cak" d="M540 92l-30 56h22l-18 50 52-68h-24l20-38z" fill="#ffe27a"/>')
    if tema in ("yagmur", "firtina"):
        p += [f'<path class="damla" style="animation-duration:{sayi(.55, .95)}s;animation-delay:-{sayi(0, 1)}s" d="M{x} -24l-5 20" '
              f'stroke="#dbe9ff" stroke-opacity="{sayi(.4, .9)}" stroke-width="2" stroke-linecap="round"/>' for x in (sayi(0, 760) for _ in range(70))]
    if tema == "kar":
        p += [f'<circle class="tane" style="animation-duration:{sayi(5, 11)}s;animation-delay:-{sayi(0, 11)}s" cx="{sayi(0, 720)}" cy="-8" r="{sayi(1.6, 4.4)}" fill="#fff"/>' for _ in range(60)]
    if tema == "sis":
        p += [f'<rect class="sis" style="animation-duration:{11 + i * 3}s" x="{-260 + i * 50}" y="{84 + i * 50}" width="1060" height="30" fill="#fff" fill-opacity=".26" filter="url(#b)"/>' for i in range(4)]
    if tema == "kar":
        p.append('<path d="M0 306q200 6 380-20t340-26v60H0z" fill="#fff" fill-opacity=".85"/>')
    dalga = "M-120 {0}q30-9 60 0t60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0 60 0V330H-120z"
    p.append(f'<path class="dalga" d="{dalga.format(278)}" fill="#fff" fill-opacity=".16"/>' if tema != "kar" else "")
    p.append(f'<g transform="translate(560 196)"><g class="yuz">{_ordek(tema, gunduz, derece)}</g></g>')
    p.append(f'<path class="dalga ters" d="{dalga.format(288)}" fill="{gok[0]}" fill-opacity=".7"/>' if tema != "kar" else
             '<path d="M360 320q140-40 360-34v34z" fill="#fff"/>')
    css = ("@keyframes don{to{transform:rotate(360deg)}}@keyframes yildiz{50%{opacity:.15}}@keyframes bulut{50%{transform:translateX(26px)}}"
           "@keyframes damla{to{transform:translate(-80px,350px)}}@keyframes tane{50%{transform:translate(22px,170px)}to{transform:translate(-10px,345px)}}"
           "@keyframes sis{50%{transform:translateX(130px)}}@keyframes dalga{to{transform:translateX(60px)}}"
           "@keyframes yuz{0%,100%{transform:rotate(-3deg)}50%{transform:translateY(5px) rotate(3deg)}}@keyframes cak{0%,91%,94%,100%{opacity:0}92%,95%{opacity:.75}}"
           ".don{animation:don 60s linear infinite}.yildiz{animation:yildiz 4s ease-in-out infinite}.bulut{animation:bulut 18s ease-in-out infinite}"
           ".damla{animation:damla .8s linear infinite}.tane{animation:tane 8s linear infinite}.sis{animation:sis 12s ease-in-out infinite}"
           ".dalga{animation:dalga 5s linear infinite}.ters{animation-direction:reverse}.cak{opacity:0;animation:cak 7s linear infinite}"
           ".yuz{transform-origin:55px 60px;animation:yuz 4.5s ease-in-out infinite}")
    return _svg("".join(p), "720 320", css)


def _sayfa_yagisi(tema):
    """Sayfanın üstünde, yazıyı örtmeyecek kadar soluk yağmur veya kar; ötekilerde boş."""
    rnd = random.Random(3)
    if tema in ("yagmur", "firtina"):
        ic = "".join(f'<path d="M{rnd.randint(6, 474)} {rnd.randint(0, 455)}l-5 20" stroke="#7fa3dd" stroke-width="1.5" stroke-linecap="round"/>' for _ in range(40))
        return _svg(ic, "480 480"), "2.6s", ".3"
    if tema == "kar":
        ic = "".join(f'<circle cx="{rnd.randint(6, 474)}" cy="{rnd.randint(6, 474)}" r="{rnd.choice((1.6, 2.2, 3))}" fill="#a9c4ee"/>' for _ in range(38))
        return _svg(ic, "480 480"), "26s", ".5"
    return None


STIL = """<style>
.sahne{position:relative;border-radius:24px;overflow:hidden;min-height:320px;padding:28px 30px;box-sizing:border-box;margin:6px 0 10px;
  background-size:cover;background-position:right bottom;color:#fff;text-shadow:0 1px 10px rgba(20,10,40,.45)}
.sahne .yer{font-size:1.5rem;font-weight:700;line-height:1.2;max-width:70%}
.sahne .ulke{opacity:.9}
.sahne .derece{font-size:clamp(4.6rem,15vw,6.6rem);font-weight:800;line-height:1.05;letter-spacing:-.04em;margin:8px 0 2px}
.sahne .durum{font-size:1.25rem;font-weight:600;max-width:62%}
.sahne .olcu{margin-top:6px;max-width:58%;line-height:1.5}
.sahne .bekle{font-size:1.6rem;font-weight:700;line-height:1.25;max-width:24ch;margin-bottom:10px}
.kartlar{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:2px 0 8px}
.kart{border-radius:16px;padding:16px 16px 14px;background:color-mix(in srgb,currentColor 7%,transparent);display:flex;flex-direction:column}
.kart.icecek{background:color-mix(in srgb,#ff6b35 15%,transparent)}
.kart,[data-testid="stChatMessage"]{position:relative;z-index:2}
.kart b{font-size:1.08rem;line-height:1.25}
.kart .bilgi{font-size:.84rem;opacity:.78;margin:3px 0 9px}
.kart .ozet{font-size:.95rem;line-height:1.48;margin-bottom:10px;overflow-wrap:anywhere}
.kart .alt{font-size:.84rem;line-height:1.45;opacity:.82;margin-top:auto}
.kart .alt a{color:inherit;text-decoration:underline}
.yagis{position:fixed;left:0;right:0;top:-480px;bottom:0;pointer-events:none;z-index:1;background-size:480px 480px;animation:yagis linear infinite}
@keyframes yagis{to{transform:translate3d(0,480px,0)}}
section[data-testid="stSidebar"] button{text-align:left}
@media (max-width:640px){.kartlar{grid-template-columns:1fr}.sahne{padding:22px 20px;min-height:330px}}
@media (prefers-reduced-motion:reduce){.yagis{display:none}}
</style>"""


def sahne(w):
    tema, gunduz = w.get("tema", "bulut"), w.get("gunduz", True)
    resim = sahne_resmi(tema, gunduz, w["current_degree"])
    yagis = _sayfa_yagisi(tema)
    ulke = f'<div class="ulke">{escape(w["country"])}</div>' if w.get("country") else ""
    html = (f'<div class="sahne" style="background-image:url({resim})"><div class="yer">{escape(w["city"])}</div>{ulke}'
            f'<div class="derece">{w["current_degree"]}°C</div><div class="durum">{escape(w["condition"])}</div>'
            f'<div class="olcu">Hissedilen {w["feelslike_c"]}°C<br>Nem %{w["humidity"]}' + (f', rüzgâr {w["ruzgar"]} km/sa' if "ruzgar" in w else "") + '</div></div>')
    if yagis:
        html += f'<div class="yagis" style="background-image:url({yagis[0]});animation-duration:{yagis[1]};opacity:{yagis[2]}"></div>'
    return html


def bekleme(soruluyor):
    return (f'<div class="sahne" style="background-image:url({sahne_resmi("acik", True, 20)})"><div class="bekle">Hava nasıl, ona göre seçelim</div>'
            '<div class="olcu">' + ("Tarayıcın konumunu soracak. İzin verirsen hava durumun ve önerilerin hemen gelir. İstemezsen yukarıya şehrini yaz."
                                     if soruluyor else "Yukarıya şehrini yaz; hava durumun ve önerilerin hemen gelsin.") + '</div></div>')


def film_karti(f):
    baglar = []
    if f.get("sayfa"):
        baglar.append(("https://tr.wikipedia.org/wiki/" + quote(f["sayfa"].replace(" ", "_")), "Vikipedi"))
    if f.get("kaynak", "").startswith("en:"):
        baglar.append(("https://en.wikipedia.org/wiki/" + quote(f["kaynak"][3:].replace(" ", "_")), "İngilizce Vikipedi"))
    elif f.get("kaynak", "").startswith("http"):
        baglar.append((f["kaynak"], "Kaynak"))
    kaynak = ", ".join(f'<a href="{escape(u, quote=True)}" target="_blank" rel="noopener nofollow">{ad}</a>' for u, ad in baglar)
    kadro = f'{escape(f["kadro"])}' if f.get("kadro") else ""
    alt = "<br>".join(x for x in (kadro, kaynak) if x)
    return (f'<div class="kart"><b>{"📺" if f["tip"] == "Dizi" else "🎬"} {escape(f["ad"])}</b><div class="bilgi">{escape(f["bilgi"].replace(" • ", ", "))}</div>'
            f'<div class="ozet">{escape(f["ozet"])}</div><div class="alt">{alt}</div></div>')


def icecek_karti(i):
    simge = next((s for e, s in (("Alkolsüz Kokteyl", "🍹"), ("Kahve", "☕️"), ("Çay", "🍵"), ("Meyveli", "🍋")) if e in i["etiket"]),
                 "🥛" if "Sıcak" in i["etiket"] else "🧊")
    return (f'<div class="kart icecek"><b>{simge} {escape(i["ad"])}</b><div class="bilgi">{escape(", ".join(i["etiket"]))}</div>'
            f'<div class="ozet">{escape(i["aciklama"])}</div><div class="alt">{escape(i.get("hazirlik", ""))}</div></div>')


def kartlar(parcalar):
    return f'<div class="kartlar">{"".join(parcalar)}</div>'
