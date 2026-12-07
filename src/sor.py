# ASAMA 7 — Guvenilir kaynakli cevap
#
# 11_cevap.py'nin uzerine UC sey ekler. Ucu de PROGRAM tarafindan yapilir,
# yapay zekanin iyi niyetine BIRAKILMAZ:
#
#   1. Yururlukten kaldirilmis (mulga) madde uyarisi
#   2. Cevapta anilan madde numaralarinin dogrulanmasi
#   3. Kullanilan maddelerin tam metninin gosterilmesi
#
# Kullanim:
#   uv run python src/sor.py "Basın özgürlüğünün sınırları nelerdir?"
#   uv run python src/sor.py --hizli "soru"    (8 sn, daha az guvenilir)

import json
import sys
import textwrap
import time

import arama          # src/arama.py  -- ortak arama motoru
import atif           # src/atif.py   -- madde referansi desenleri
import belgeler       # src/belgeler.py -- kimlik ve cozumleme kurallari
import cevap          # src/cevap.py  -- ORTAK cevap katmani (talimat + LLM cagrisi)

# .env okuma, sistem talimati ve LLM cagrisi artik src/cevap.py icinde.
# Burada kendi kopyalari vardi ve eval/03'unkilerden AYRILMISLARDI:
# talimatin 6. kurali ve kaynak etiketindeki atif sebebi olcumde yoktu.

# Dosya yollari ve embedding modeli artik src/arama.py icinde tanimli.
# Hangi yapay zekanin calisacagi burada YAZMAZ, .env dosyasinda yazar.
# Kodda yedek deger yoktur: .env neyse odur. Eksik satir varsa program durur.
KAC_KAYNAK = 5
EKRAN_GENISLIGI = 76

# Cevapta gecen madde numaralarini yakalayan iki desen.
# Turkce ayni seyi iki turlu yazar, ikisini de aramamiz gerekiyor:
# Cevapta anilan madde numaralarini cikarma isi src/atif.py'de
# (anilan(), "serbest metin lehcesi"). Burada kendi kopyasi vardi ve ESKIMISTI:
# noktali yazim ("3. maddesi") deseni onda yoktu, yani bu program eval/'in
# yakaladigi bazi gecerli atiflari "dogrulanamayan" sayiyordu. Kopya silindi.

def yazdir_sarmali(metin, girinti="    "):
    """Uzun metni ekrana sigacak sekilde satirlara boler."""
    for satir in textwrap.wrap(metin, width=EKRAN_GENISLIGI):
        print(girinti + satir)


# --- Argumanlari coz --------------------------------------------------
argumanlar = sys.argv[1:]
hizli_mod = "--hizli" in argumanlar       # her calistirmada degisebilen secim

# BELGE FILTRESI. Arayuzde acilir liste var; burada bayrak. Ikisi de
# arama.ara(belge=...) cagiriyor -- iki on yuzun ayrismamasi icin.
belge = next((a.split("=", 1)[1] for a in argumanlar
              if a.startswith("--belge=")), None)
if belge and belge not in belgeler.BELGELER:
    raise SystemExit(f"Bilinmeyen belge: {belge}\n"
                     f"Secenekler: {', '.join(belgeler.BELGELER)}")

soru = " ".join(a for a in argumanlar if not a.startswith("--")).strip()
if not soru:
    raise SystemExit(
        'Kullanim: uv run python src/sor.py [--hizli] [--belge=ANAHTAR] "soru"\n'
        f'  --belge secenekleri: {", ".join(belgeler.BELGELER)}\n'
        'Lokal mi bulut mu calisacagi .env dosyasindaki LLM_MODU satirinda yazar.'
    )

# --- Arama motorunu yukle ---------------------------------------------
# Maddeler, vektorler, kelime indeksi ve embedding modeli: hepsi icinde.
motor = arama.yukle()
# Baglanti: degisen SADECE su uc sey -> adres, anahtar, model adi.
# Programin geri kalani ikisinde de birebir ayni calisir.
# Butun ayarlar .env dosyasindan gelir. Kod, karsisinda ne oldugunu bilmez:
# lokal bir program mi, OpenAI mi, baska bir servis mi -- fark etmez.


llm, ADRES, LLM_MODELI = cevap.istemci()
print(f"\nYapay zeka: {LLM_MODELI}   @   {ADRES}")

# --- 1) Soruya en yakin maddeleri bul --------------------------------
# Melez arama: anlam aramasinin ilk 4'u + kelime aramasindan 1 koltuk.
sonuclar = arama.ara(motor, soru, toplam=KAC_KAYNAK, belge=belge)
kaynaklar = [sonuc["kayit"] for sonuc in sonuclar]

print(f"\n{'#' * EKRAN_GENISLIGI}")
print(f"SORU: {soru}")
print(f"{'#' * EKRAN_GENISLIGI}\n")

print("BULUNAN MADDELER   (bulan arama | anlam benzerligi | kelime puani)")
for sira, sonuc in enumerate(sonuclar, start=1):
    kayit = sonuc["kayit"]
    isaret = "  [YÜRÜRLÜKTEN KALDIRILMIŞ]" if kayit["mulga"] else ""
    print(f"  {sira}. [{sonuc['nereden']:<6}] anlam {sonuc['anlam_skoru']:.3f}"
          f"  kelime {sonuc['kelime_skoru']:5.2f}   {kayit['kaynak']}{isaret}")
    print(f"     {kayit['madde_basligi'] or '(başlıksız)'}")

# --- YENI 1) Mulga uyarisini PROGRAM basar ---------------------------
mulga_olanlar = [k for k in kaynaklar if k["mulga"]]
if mulga_olanlar:
    print(f"\n{'!' * EKRAN_GENISLIGI}")
    print("  DİKKAT — aşağıdaki maddeler YÜRÜRLÜKTEN KALDIRILMIŞTIR:")
    for kayit in mulga_olanlar:
        print(f"     {kayit['kaynak']} — {kayit['madde_basligi']}")
        print(f"        {kayit['metin'][:70]}")
    print("  Cevapta bu maddelerden söz ediliyorsa, o hükümler ARTIK GEÇERLİ DEĞİLDİR.")
    print(f"{'!' * EKRAN_GENISLIGI}")

# --- 2) Yapay zekaya gonder ------------------------------------------
kullanici_mesaji = cevap.kullanici_mesaji(sonuclar, soru)

# reasoning_effort yalnizca lokal GLM icin; bulut modelleri bu ayari istemiyor.
# --hizli: modelin "dusunme" adimini kapatmaya calisir.
# Her model bunu desteklemiyor; desteklemezse asagidaki merdiven halleder.
print(f"\nYapay zeka düşünüyor{' (hızlı mod)' if hizli_mod else ''}...")

# Ayar merdiveni src/cevap.py icinde -- her model her ayari kabul etmiyor.
t0 = time.perf_counter()
yanit, kacinci, hatalar = cevap.sor(llm, LLM_MODELI, kullanici_mesaji, hizli=hizli_mod)
for sira, hata in hatalar:
    print(f"  ! deneme {sira} basarisiz: {str(hata)[:130]}")
if yanit is None:
    raise SystemExit(f"\nLLM cagrisi basarisiz oldu:\n  {hatalar[-1][1]}")
if kacinci > 1:
    print(f"  (not: model bazi ayarlari kabul etmedi, {kacinci}. denemede calisti)")
gecen_sure = time.perf_counter() - t0
# DIKKAT -- bu degisken "cevap" OLAMAZ: src/cevap.py da o adla import
# edildi ve bu atama modul duzeyinde. Burada sansla calisiyordu (butun
# cevap.* cagrilari bu satirdan ONCE geciyor); eval/03'te ayni hata
# donguyle birlestigi icin AttributeError verdi.
cevap_metni = yanit.choices[0].message.content or ""

print(f"\n{'=' * EKRAN_GENISLIGI}")
print(f"CEVAP   ({gecen_sure:.0f} saniye)")
print(f"{'=' * EKRAN_GENISLIGI}")
print(cevap_metni)

# --- YENI 2) Atif kontrolu -------------------------------------------
anilanlar = atif.anilan(cevap_metni)
# ara() atif sinirina takilip dusurdugu maddeleri buraya yazar.
# Terminalde print ciktisi zaten gorunuyor; bu kume rozet/etiket ayrimi icin.
dusen_kumesi = {d["hedef"] for d in arama.DUSEN_ATIFLAR}
kaynak_sozlugu = {belgeler.kimlik(k): k for k in kaynaklar}
kaynak_kumesi = set(kaynak_sozlugu)

print(f"\n{'-' * EKRAN_GENISLIGI}")
print("ATIF KONTROLÜ  (cevapta anılan her madde numarası denetlendi)")
print(f"{'-' * EKRAN_GENISLIGI}")

if not anilanlar:
    print("  Cevapta hiçbir madde numarası anılmamış.")

dogrulananlar = []
for anilan in sorted(anilanlar, key=lambda x: (x[0] or "", x[1], x[2])):
    ad = belgeler.anilan_adi(anilan)

    durum, eslesenler = belgeler.cozumle(anilan, kaynak_kumesi)
    if durum == "dogru":
        kayit = kaynak_sozlugu[eslesenler[0]]
        ek = "   *** YÜRÜRLÜKTEN KALDIRILMIŞ ***" if kayit["mulga"] else ""
        print(f"  [DOĞRU]         {ad:<30} kaynaklar arasında{ek}")
        dogrulananlar.append(kayit)
    elif durum == "tek_eslesme":
        # Belge adi yazilmamis ama uyan tek kaynak var. TAHMIN -- kesin degil.
        # Soru isaretiyle gosteriyoruz; tahmini kesinlik gibi sunmak yanlis.
        kayit = kaynak_sozlugu[eslesenler[0]]
        print(f"  [DOĞRU?]        {ad:<30} belge adı yazılmamış → {kayit['kaynak']}")
        dogrulananlar.append(kayit)
    elif durum == "belirsiz":
        # Model belge adini yazmamis ve birden fazla kaynak uyuyor.
        # "Dogru" saymak olmayan bir kesinligi varmis gibi gostermek olurdu.
        adlar = ", ".join(kaynak_sozlugu[k]["kaynak"] for k in eslesenler)
        print(f"  [BELİRSİZ]      {ad:<30} hangi belge? -> {adlar}")
        dogrulananlar.extend(kaynak_sozlugu[k] for k in eslesenler)
    elif belgeler.dusende_var_mi(anilan, dusen_kumesi):
        # KIRMIZI DEGIL. Madde kaynaklarda yok ama sebebi modelin uydurmasi
        # degil: atif siniri onu dusurdu, yani eksiklik BIZDE. Arayuzde bu
        # ayrim 7 Aralik'ta yapildi; burada yapilmasaydi iki on yuz sessizce
        # ayrilirdi.
        print(f"  [SINIR DOLDU]   {ad:<30} gönderilemedi, denetlenemedi")
    else:
        print(f"  [DOĞRULANAMADI] {ad:<30} kaynaklar arasında YOK")

# --- YENI 3) Kullanilan maddelerin tam metni -------------------------
if dogrulananlar:
    dogrulananlar = sorted({belgeler.kimlik(k): k for k in dogrulananlar}.values(),
                           key=belgeler.kimlik)
    print(f"\n{'-' * EKRAN_GENISLIGI}")
    print("KULLANILAN MADDELERİN TAM METNİ  (kendi gözünle doğrula)")
    print(f"{'-' * EKRAN_GENISLIGI}")
    for kayit in dogrulananlar:
        ek = "  [YÜRÜRLÜKTEN KALDIRILMIŞ]" if kayit["mulga"] else ""
        print(f"\n  ── {kayit['kaynak']} · {kayit['madde_basligi']}{ek}")
        yazdir_sarmali(kayit["metin"])

print()