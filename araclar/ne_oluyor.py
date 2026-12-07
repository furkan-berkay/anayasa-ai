# RONTGEN — sorunun programin icinde gectigi duraklari tek tek gosterir.
# sor.py ile AYNI isi yapar, sadece her adimda durup
# icerideki degerleri ekrana basar.
#
# Kullanim:  uv run python araclar/ne_oluyor.py "grev hakkı var mı"

import json
import re
import sys

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

sys.path.insert(0, "src")   # arama.py src/ klasorunde; Python oraya da baksin
import arama                # atif haritasi ve kelimele() icin
import atif                 # atif deseni (src/atif.py)
import belgeler             # belge defteri (src/belgeler.py)
import cevap                # cevap katmani (src/cevap.py) -- talimat ve mesaj

# .env'i src/cevap.py okuyor (load_dotenv orada) -- burada ikinci kez
# okumaya gerek yok; cevap.istemci() cagrildiginda hazir olur.

soru = " ".join(sys.argv[1:]).strip() or "grev hakkı var mı"
G = 76

def basli(no, baslik):
    print(f"\n{'=' * G}\nDURAK {no} — {baslik}\n{'=' * G}")


# ---------------------------------------------------------------------
basli(1, "Yazdigin metin programin icine giriyor")
print(f"  sor.py -> soru = sys.argv")
print(f"  soru = {soru!r}")
print(f"  Su an bu sadece HARFLER. Bilgisayar anlamini bilmiyor.")

# ---------------------------------------------------------------------
basli(2, "Belge metinleri dosyadan okunuyor  (arama.py -> yukle)")
# Defterdeki BUTUN belgeler. Onceden sadece chunks.jsonl (Anayasa) okunuyordu;
# ikinci ve ucuncu kanun eklenince bu arac onlari hic gormuyordu.
kayitlar = belgeler.chunklari_oku()
for anahtar, belge in belgeler.BELGELER.items():
    n = sum(1 for k in kayitlar if k["belge_no"] == belge["belge_no"])
    print(f"  {belge['belge_adi']:<32} {n:>4} madde   ({belge['chunk']})")
print(f"  {'TOPLAM':<32} {len(kayitlar):>4} madde")
print(f"\n  17. satirin dosyadaki HAM hali (JSONL: her satir bir madde):")
print(f"    {json.dumps(kayitlar[16], ensure_ascii=False)[:190]}...")
print(f"\n  Python'a cevrildikten sonra icindeki alanlar:")
for alan, deger in kayitlar[16].items():
    if alan in ("embed_metni", "metin"):
        deger = str(deger)[:55] + "..."
    print(f"    {alan:<20} = {deger}")
print(f"\n  DIKKAT: PDF'e hic dokunulmuyor. Bu dosyayi biz onceden urettik.")

# ---------------------------------------------------------------------
basli(3, "Sayilar dosyadan okunuyor  (arama.py -> yukle)")
# Chunk'lar hangi sirayla okunduysa vektorler de AYNI sirayla birlestirilmeli;
# satir i ile vektor i eslesmesi buna bagli (bkz. arama.yukle).
vektorler = np.vstack([np.load(b["vektor"]) for b in belgeler.BELGELER.values()])
for b in belgeler.BELGELER.values():
    print(f"  Dosya : {b['vektor']}")
print(f"  Sekil : {vektorler.shape}  ->  {vektorler.shape[0]} satir, her satirda {vektorler.shape[1]} sayi")
print(f"\n  17. maddenin sayilarindan ilk 8'i:")
print(f"    {np.round(vektorler[16][:8], 4)}")
print(f"  ...boyle {vektorler.shape[1]} tane.")
print(f"\n  Bu dosyada HIC YAZI YOK. Hangi satirin hangi maddeye ait oldugunu")
print(f"  sadece SIRA belirliyor:")
print(f"    vektorler[16]  <->  kayitlar[16] = {kayitlar[16]['kaynak']}")

# ---------------------------------------------------------------------
# 7 ARALIK: bu durak YOKTU. Gercek sistem soruyu vektore cevirmeden ONCE
# yazimini duzeltiyor; bu arac duzeltmiyordu. Yazim hatali bir soruda arac
# gercek sistemden BASKA bir hikaye anlatiyordu -- Eylul'de bu dosyada
# bulunan bes kusurun aynisi: arac gercek modulu cagirmak yerine kendi
# kopyasini isletiyor ve kopya sessizce eskiyor.
basli("3b", "Sorunun yazimi duzeltiliyor  (arama.py -> yazimi_duzelt)")
dagarcik = {k for kayit in kayitlar for k in arama.kelimele(kayit["embed_metni"])}
print(f"  Sozluk: belgelerde gecen {len(dagarcik):,} farkli kelime.")
print(f"  Kural : dagarcikta OLMAYAN kelime, en yakinina cevrilir --")
print(f"          ama ancak ILK HARF tutuyorsa (yoksa 'evime' -> 'cevirme' olur).")
duzeltilmis = arama.yazimi_duzelt(soru, dagarcik) if arama.YAZIM_DUZELTME else soru
if duzeltilmis != soru:
    print(f"\n  {soru!r}")
    print(f"  -> {duzeltilmis!r}")
    print(f"\n  BUNDAN SONRAKI HER ADIM duzeltilmis soruyu kullanir.")
else:
    print(f"\n  Bu soruda degisiklik yok: butun kelimeler zaten taninmis.")
soru = duzeltilmis

# ---------------------------------------------------------------------
basli(4, "Soru da ayni araca verilip sayiya cevriliyor  (arama.py -> ara)")
model = SentenceTransformer("BAAI/bge-m3", device="mps")
soru_vektoru = model.encode(soru, normalize_embeddings=True)
print(f"  Kullanilan arac: BAAI/bge-m3")
print(f"  -> Maddeleri de BUNUNLA cevirmistik. Ayni arac olmasi sart.")
print(f"\n  soru_vektoru: {soru_vektoru.shape[0]} sayi")
print(f"  Ilk 8'i: {np.round(soru_vektoru[:8], 4)}")
print(f"\n  ARTIK IKISI DE AYNI DILDE.")

# ---------------------------------------------------------------------
basli(5, "BENZERLIK hesabi — programin kalbi  (arama.py -> ara)")
i = 53 if len(kayitlar) > 53 else 0
print(f"  Ornek: soru ile {kayitlar[i]['kaynak']} ne kadar benziyor?")
print(f"\n  Kural: iki sayi listesini eslestirip CARP, sonra hepsini TOPLA.")
print(f"\n  Ilk 3 carpim:")
for j in range(3):
    print(f"    soru[{j}]={soru_vektoru[j]:+.4f}  x  madde[{j}]={vektorler[i][j]:+.4f}  =  {soru_vektoru[j]*vektorler[i][j]:+.6f}")
elle_toplam = 0.0
for j in range(len(soru_vektoru)):
    elle_toplam += float(soru_vektoru[j]) * float(vektorler[i][j])
print(f"\n  1024 carpimin toplami (elle, dongu ile) : {elle_toplam:.6f}")
print(f"  numpy'nin tek satirda hesapladigi        : {float(vektorler[i] @ soru_vektoru):.6f}")
print(f"  -> AYNI SEY. '@' isareti sadece bu dongunun kisayolu.")

# ---------------------------------------------------------------------
basli(6, f"{len(kayitlar)} maddenin HEPSI icin ayni hesap  (arama.py -> ara)")
skorlar = vektorler @ soru_vektoru
print(f"  skorlar = vektorler @ soru_vektoru")
print(f"  Tek satirda {vektorler.shape[0]} x {vektorler.shape[1]} = {vektorler.size:,} carpma yapildi.")
print(f"  Sonuc: {skorlar.shape[0]} tane skor, her madde icin bir tane.")
print(f"\n  Ilk 6 maddenin skoru:")
for j in range(6):
    print(f"    {kayitlar[j]['kaynak']:<16} {skorlar[j]:.4f}")
print(f"\n  En dusuk: {skorlar.min():.4f}    En yuksek: {skorlar.max():.4f}")

# ---------------------------------------------------------------------
basli(7, "5 KOLTUGUN DAGITILMASI  (arama.py -> ara)")
print("  Sistem TEK arama yapmiyor. IKI ayri arama yapip koltuklari paylastiriyor.\n")

# --- a) Anlam aramasinin siralamasi -----------------------------------
anlam_sirasi = np.argsort(skorlar)[::-1]
print("  a) ANLAM ARAMASI  (yukaridaki carp-topla hesabinin sonucu)")
for n, idx in enumerate(anlam_sirasi[:6], 1):
    print(f"       {n}. {kayitlar[idx]['kaynak']:<16} benzerlik {skorlar[idx]:.4f}  {kayitlar[idx]['madde_basligi'][:30]}")

# --- b) Kelime aramasi ------------------------------------------------
bm25 = BM25Okapi([arama.kelimele(k["embed_metni"]) for k in kayitlar])
kelime_skoru = bm25.get_scores(arama.kelimele(soru))
kelime_sirasi = np.argsort(kelime_skoru)[::-1]
print("\n  b) KELIME ARAMASI (BM25)  — anlami bilmez, kelime eslesmesine bakar")
for n, idx in enumerate(kelime_sirasi[:3], 1):
    print(f"       {n}. {kayitlar[idx]['kaynak']:<16} bm25 puani {kelime_skoru[idx]:6.2f}  {kayitlar[idx]['madde_basligi'][:30]}")

# --- c) Koltuk dagitimi -----------------------------------------------
print("\n  c) KURAL: ilk 4 koltuk ANLAM aramasindan, 5. koltuk KELIME aramasindan")
secilen, alinan = [], set()
for idx in anlam_sirasi[:4]:
    secilen.append((idx, "anlam")); alinan.add(idx)
for idx in kelime_sirasi:
    if idx not in alinan and kelime_skoru[idx] > 0:
        secilen.append((idx, "kelime")); alinan.add(idx)
        print(f"       5. koltuk -> {kayitlar[idx]['kaynak']} (bm25 {kelime_skoru[idx]:.2f})")
        break
else:
    print("       kelime aramasinin puani 0, koltuk verilmedi")

# --- d) Atif takibi ---------------------------------------------------
harita = atif.harita_kur(kayitlar)
# KIMLIK UCLU. Burada {madde_no: i} vardi; harita ise (belge_no, tur, no) ile
# anahtarli. Arama hicbir zaman tutmuyordu ve arac "yonlendirme cikmadi" diyordu
# -- gercek sistem ayni soruda uc madde ekliyorken. 16 Eylul'de bulundu.
kimlik_indeksi = {belgeler.kimlik(k): i for i, k in enumerate(kayitlar)}
print(f"\n  d) ATIF TAKIBI: ilk {arama.ATIF_KAYNAK_SAYISI} sonucun metninde"
      f" baska maddeye yonlendirme var mi? (en fazla {arama.EN_FAZLA_ATIF} eklenir)")
eklenen = 0
for idx, _ in secilen[:arama.ATIF_KAYNAK_SAYISI]:
    k = kayitlar[idx]
    for hedef in sorted(harita.get(belgeler.kimlik(k), ())):
        if eklenen >= arama.EN_FAZLA_ATIF:
            # Sabit 3 yaziliydi; ayar degisse arac yalan soylerdi.
            # Ve dusen maddeyi SOYLEMIYORDU -- aracin isi tam olarak
            # "ne oluyor" demek; sessizce dusurmek onun isine aykiri.
            print(f"       {k['kaynak']} -> {belgeler.anilan_adi(hedef)}"
                  f"   SINIR DOLDU ({arama.EN_FAZLA_ATIF}), EKLENEMEDI")
            break
        hedef_adi = belgeler.anilan_adi(hedef)
        j = kimlik_indeksi.get(hedef)
        if j is None or j in alinan:
            print(f"       {k['kaynak']} -> {hedef_adi}   (zaten listede, atlandi)")
            continue
        alinan.add(j)
        secilen.append((j, f"atif({k['kaynak']})"))
        eklenen += 1
        print(f"       {k['kaynak']} -> {hedef_adi}   EKLENDI")
if eklenen == 0:
    print("       (bu soruda eklenecek yonlendirme cikmadi)")

print("\n  SONUC — yapay zekaya gidecek maddeler:")
for n, (idx, nereden) in enumerate(secilen, 1):
    print(f"    {n}. [{nereden:<18}] {kayitlar[idx]['kaynak']:<16} {kayitlar[idx]['madde_basligi'][:32]}")
kaynaklar = [kayitlar[idx] for idx, _ in secilen]
print(f"\n  ARAMA BURADA BITTI. {len(kaynaklar)} madde secildi.")

# ---------------------------------------------------------------------
basli(8, "Secilen maddeler, okunabilir tek bir metne cevriliyor  (cevap.py -> kullanici_mesaji)")
# Metni BIZ kurmuyoruz; urunun kurdugu fonksiyonu cagiriyoruz. Burada kendi
# kopyasi vardi ve eskimisti (mulga isareti ve atif sebebi yoktu) -- yani bu
# arac, sisteme gitmeyeni gosteriyordu.
sonuclar = [{"kayit": kayitlar[idx], "nereden": nereden} for idx, nereden in secilen]
kullanici_mesaji = cevap.kullanici_mesaji(sonuclar, soru)
for n, blok in enumerate(kullanici_mesaji.split("\n\n")[1:-1], 1):
    print(f"  Blok {n}: {len(blok):>5} karakter  ->  {blok[:58]}...")
print(f"\n  {len(sonuclar)} blok birlestirildi -> {len(kullanici_mesaji)} karakterlik tek metin")
print(f"  Kose parantezli etiketleri BIZ yaziyoruz; yapay zeka tahmin etmiyor.")

# ---------------------------------------------------------------------
# Talimatin DORDUNCU kopyasi buradaydi ve eskimisti: 5 kurali vardi, mulga
# kurali ve belge adi kurali yoktu. Bu aracin tek isi sisteme gideni OLDUGU
# GIBI gostermek; kendi kopyasini gostermesi, hicbir sey gostermemesinden kotu.
SISTEM_TALIMATI = cevap.SISTEM_TALIMATI

basli(9, "Yapay zekaya giden metnin TAMAMI  (cevap.py -> sor)")
print("  ┌─ system mesaji: 'nasil davran' " + "─" * 39)
for s in SISTEM_TALIMATI.splitlines():
    print("  │ " + s[:72])
print("  ├─ user mesaji: maddeler + soru " + "─" * 40)
satirlar = kullanici_mesaji.splitlines()
for s in satirlar[:12]:
    print("  │ " + s[:72])
print(f"  │ ... (toplam {len(satirlar)} satir, {len(kullanici_mesaji)} karakter)")
for s in satirlar[-2:]:
    print("  │ " + s[:72])
print("  └" + "─" * 72)
print("\n  BU KADAR. Yapay zeka Anayasa'yi bilmiyor; sadece bu metni okuyor.")

# ---------------------------------------------------------------------
basli(10, "Gonderiliyor, cevap geliyor  (cevap.py -> sor)")
# Adres, model ve anahtar KODA YAZILMAZ; .env dosyasindan gelir.
# Burada .env'i KENDI okuyan uc satir vardi (os.environ[...] x3) ve kendi
# OpenAI istemcisini kuruyordu. src/cevap.py zaten bu isin tek sahibi --
# ikinci bir kopya zaman icinde sessizce ayrisir. Bu dosyada tam olarak
# bu yasandi: sistem talimatinin DORDUNCU kopyasi burada eskimisti.
llm, ADRES, LLM_MODELI = cevap.istemci()
print(f"  Baglanilan: {LLM_MODELI} @ {ADRES}")
yanit = llm.chat.completions.create(
    model=LLM_MODELI,
    temperature=0,
    messages=[
        {"role": "system", "content": SISTEM_TALIMATI},
        {"role": "user", "content": kullanici_mesaji},
    ],
    extra_body={"reasoning_effort": "none"},
)
cevap = yanit.choices[0].message.content or ""
print(f"  Giden : {yanit.usage.prompt_tokens} token")
print(f"  Gelen : {yanit.usage.completion_tokens} token")
print(f"\n  CEVAP:\n  {'-' * 70}")
for s in cevap.splitlines():
    print("  " + s[:74])

# ---------------------------------------------------------------------
basli(11, "Program cevabi denetliyor  (atif.py -> anilan)")
DESEN_ONDE = re.compile(r"(Geçici\s+)?[Mm]adde\s*['’`]?\s*(\d+)\b(?![/.]\d)")
DESEN_ARKADA = re.compile(r"(\d+)\s*(?:nci|ncı|inci|ıncı|uncu|üncü)\s*(?:maddesi|madde)", re.I)

print("  Desen 1 taraniyor: 'Madde <sayi>' kalibi")
onde = list(DESEN_ONDE.finditer(cevap))
if not onde:
    print("     (bu kalipta bir sey bulunamadi)")
for e in onde:
    cevre = cevap[max(0, e.start() - 20):e.end() + 8].replace("\n", " ")
    print(f"     bulundu: ...{cevre}...  -> numara {e.group(2)}")

print("  Desen 2 taraniyor: '<sayi> nci madde' kalibi")
arkada = list(DESEN_ARKADA.finditer(cevap))
if not arkada:
    print("     (bu kalipta bir sey bulunamadi)")
for e in arkada:
    cevre = cevap[max(0, e.start() - 14):e.end() + 6].replace("\n", " ")
    print(f"     bulundu: ...{cevre}...  -> numara {e.group(1)}")

anilanlar = {("gecici" if e.group(1) else "madde", int(e.group(2))) for e in onde}
anilanlar |= {("madde", int(e.group(1))) for e in arkada}
kaynak_kumesi = {(k["tur"], k["madde_no"]) for k in kaynaklar}

print(f"\n  Cevapta anilan numaralar : {sorted(anilanlar) or 'yok'}")
print(f"  Elimizdeki {len(kaynak_kumesi)} kaynak      : {sorted(kaynak_kumesi)}")
print(f"\n  Karsilastirma:")
for tur, no in sorted(anilanlar):
    ad = ("Geçici Madde " if tur == "gecici" else "Madde ") + str(no)
    if (tur, no) in kaynak_kumesi:
        print(f"     {ad:<18} torbada VAR  ->  [DOGRU]")
    else:
        print(f"     {ad:<18} torbada YOK  ->  [DOGRULANAMADI]")
print()
