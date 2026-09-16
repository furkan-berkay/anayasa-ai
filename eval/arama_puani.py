# ARAMA PUANLAYICI
#
# eval/gold.jsonl icindeki sorulari sisteme sorar ve puanlar.
# ONEMLI: src/arama.py'yi kullanir -- yani programin GERCEKTEN kullandigi
# arama kodunu olcer. Kendi kopyasini tutmaz.
#
# Kullanim:  uv run python eval/arama_puani.py
#
# IKI FARKLI SEY OLCULUYOR, karistirilmamali:
#   RECALL   -- "dogru madde getirilenler arasinda mi, kacinci sirada?"
#   ISABET   -- "getirilenlerin kaci gercekten ilgili?"
# Recall %100 iken koltuklarin yarisi cope gidebilir; recall bu kusura KORDUR.
# Genel bir precision olcmek icin getirilen HER maddenin "ilgili mi" diye
# etiketlenmesi gerekir; gold set bunu vermiyor (pahali is). Onun yerine
# BU KUSURA OZEL, kesin tanimli bir sayac var: BOSA GIDEN KOLTUK. Bkz. asagi.

import json
import sys
from collections import defaultdict

sys.path.insert(0, "src")      # src/ klasorundeki modulleri gorebilmek icin
import arama
import atif                    # sorgudaki madde numarasini cikarmak icin
import belgeler                # kimlik: (belge_no, tur, madde_no)
sys.path.insert(0, "eval")
import puanlama                # gold set parmak izi icin

GOLD_YOLU = "eval/gold.jsonl"
KADEMELER = (1, 3, 5)

sorular = [json.loads(s) for s in open(GOLD_YOLU, encoding="utf-8")]
motor = arama.yukle()

isabet = {k: 0 for k in KADEMELER}
sira_puani_toplam = 0.0
cevapli_sayisi = 0
tur_sonuc = defaultdict(lambda: [0, 0])
kacanlar = []
kelime_koltugu_kullanildi = 0

# BOSA GIDEN KOLTUK
# Tanim: sorguda bir madde numarasi geciyor ve sorguda "gecici" kelimesi YOK
# ise, sonuclar arasindaki HER gecici madde bosa giden koltuktur.
#
# Neden butun gecicileri sayiyoruz, sadece ayni numaraliyi degil?
# Ilk tanim "ayni numarali" idi ve KUSURDAN DARDI: "19. madde nedir?"
# sorusunda Gecici Madde 19 ile birlikte Gecici Madde 20 de geliyordu, ama
# numarasi 19 olmadigi icin sayilmiyordu. Sayac 3 diyordu, gercek israf 5.
# Olcunun tanimi kusurdan dar olursa iyilesmeyi eksik olcersin.
#
# Genisletme savunulabilir cunku "Madde 19 ne diyor?" diye soran kimse
# HICBIR gecici maddeyi kastetmiyor -- 19'unu da 20'sini de. Gecici maddeler
# Anayasanin gecis hukumleri; numara soruldugunda istenen esas maddedir.
# Karar hala deterministik: insan yargisi gerekmiyor.
#
# Kok sebep: embedding "Madde 19" ile "Gecici Madde 19"u ayirt edemiyor,
# cunku ikisinin embed_metni'nde de 19 var.
bosa_giden = 0                 # kac koltuk
bosa_giden_sorular = []        # hangi sorularda

# BAGLAM BUYUKLUGU: soru basina NE KADAR METIN gonderiliyor?
#
# ONCE "kac kaynak" diye olculuyordu ve bu KABA BIR VEKILDI: kaynaklar esit
# buyuklukte degil. Madde 19 ~2000 karakter, Madde 1 ("Turkiye Devleti bir
# Cumhuriyettir.") 34 karakter. Ikisini "1 kaynak" diye saymak parayi ve
# modelin dikkatini yanlis olcer. Karakter, gercek maliyete cok daha yakin.
# (Token daha da dogru olurdu ama tokenizer'a bagli; karakter yeterli vekil.)
# TOPLAM_SONUC 5 ama atif takibi bunun OTESINE madde ekleyebiliyor.
# Tartismasiz objektif bir sayi; hem para hem modelin dikkati buna bagli.
# Neden var: yonlendirme eklenirken bosalan koltuklara zayif bir madde
# girdi, onun atiflari da takip edilince baglam BUYUDU. Bosa giden koltuk
# sayaci buna kordu -- gecici madde yok diye "0" diyordu.
kaynak_sayilari = []
karakter_sayilari = []

for soru in sorular:
    sonuclar = arama.ara(motor, soru["soru"])
    kaynak_sayilari.append(len(sonuclar))
    karakter_sayilari.append(sum(len(s_["kayit"]["metin"]) for s_ in sonuclar))
    if any(s["nereden"] == "kelime" for s in sonuclar):
        kelime_koltugu_kullanildi += 1

    # --- bosa giden koltuk sayimi (cevabi olmayan sorular DAHIL) ---
    sorgu_numaralari = {n for _, t, n in atif.anilan(soru["soru"]) if t == "madde"}
    if sorgu_numaralari and "geçici" not in soru["soru"].lower():
        israf = [s_["kayit"] for s_ in sonuclar if s_["kayit"]["tur"] == "gecici"]
        if israf:
            bosa_giden += len(israf)
            bosa_giden_sorular.append(
                (soru["soru"][:46], [k["kaynak"] for k in israf]))

    beklenen = {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}
    if not beklenen:
        continue
    cevapli_sayisi += 1

    # KIMLIK ile karsilastiriyoruz: (belge_no, tur, madde_no).
    # Onceden sadece madde_no vardi ve gecici maddeler None yapiliyordu --
    # tek belgede yeterliydi, iki belgede ("madde",19) hangi kanun belirsiz.
    kimlikler = [belgeler.kimlik(s["kayit"]) for s in sonuclar]
    sira = next((r for r, k in enumerate(kimlikler, 1) if k in beklenen), None)

    for k in KADEMELER:
        if sira is not None and sira <= k:
            isabet[k] += 1
    if sira is not None:
        sira_puani_toplam += 1 / sira

    tur_sonuc[soru["tur"]][1] += 1
    # DIKKAT: "ilk 5'te" diyorsak ilk 5'e bakmaliyiz. Atif takibi 5. koltugun
    # OTESINE madde ekleyebiliyor; "sira is not None" demek 6. sirada bulmayi
    # da basari saymak olurdu.
    if sira is not None and sira <= 5:
        tur_sonuc[soru["tur"]][0] += 1
    else:
        kacanlar.append((soru["tur"], soru["soru"], sorted(beklenen),
                         [s["kayit"]["kaynak"] for s in sonuclar]))

izi = puanlama.gold_parmak_izi(sorular)
print(f"\n{len(sorular)} soru  |  {cevapli_sayisi} tanesinin cevabi var")
print(f"GOLD SET: {izi['soru_sayisi']} soru, ozet {izi['ozet']}")
print("\nGENEL SONUC")
print(f"  1. sirada bulundu : {isabet[1]:>2}/{cevapli_sayisi}  %{100 * isabet[1] / cevapli_sayisi:.0f}")
print(f"  Ilk 3'te bulundu  : {isabet[3]:>2}/{cevapli_sayisi}  %{100 * isabet[3] / cevapli_sayisi:.0f}")
print(f"  Ilk 5'te bulundu  : {isabet[5]:>2}/{cevapli_sayisi}  %{100 * isabet[5] / cevapli_sayisi:.0f}")
print(f"  Sira puani (MRR)  : {sira_puani_toplam / cevapli_sayisi:.3f}")
# TARIHSEL SAYILAR BURADAN KALDIRILDI.
# Once her satirin yaninda parantez icinde "melez arama ONCESI" sayilari
# duruyordu (29/35 %83, 0.874). Gold set 35'ten 55'e cikinca bu KARSILASTIRMA
# GECERSIZ hale geldi: yeni kumede eski kumede olmayan zor sorular var.
# Ekran "%82 vs %83 -- kotulesmis" diye okunmaya davet ediyordu.
# Tarihsel sayilar docs/03-ilerleme.md'de, ait olduklari gold set ile birlikte
# duruyor. Bir sayiyi kosulundan ayirip ekrana koymak yanlis okuma uretir.

print("\nTURE GORE  (ilk 5'te bulma orani)")
for tur, (basarili, toplam) in sorted(tur_sonuc.items()):
    cubuk = "#" * round(10 * basarili / toplam)
    print(f"  {tur:<14} {basarili}/{toplam}   %{100 * basarili / toplam:>3.0f}  {cubuk}")

if kacanlar:
    print("\nILK 5'TE BULUNAMAYANLAR")
    for tur, soru, beklenen, gelen in kacanlar:
        print(f"  [{tur}] {soru}")
        print(f"      beklenen: {beklenen}   gelen: {gelen}")
else:
    print("\nBulunamayan yok.")

ort = sum(kaynak_sayilari) / len(kaynak_sayilari)
kar_ort = sum(karakter_sayilari) / len(karakter_sayilari)
print(f"\nBAGLAM BUYUKLUGU  (soru basina gonderilen)")
print(f"  kaynak   : ortalama {ort:.2f}   en fazla {max(kaynak_sayilari)}"
      f"   ({sum(1 for n in kaynak_sayilari if n > arama.TOPLAM_SONUC)} soruda"
      f" {arama.TOPLAM_SONUC}'ten fazla)")
print(f"  karakter : ortalama {kar_ort:,.0f}   en fazla {max(karakter_sayilari):,}"
      f"   -- asil maliyet bu; kaynaklar esit buyuklukte degil")

print("\nBOSA GIDEN KOLTUK  (sorguda madde numarasi var, sonuclarda gecici madde geldi)")
if bosa_giden:
    print(f"  {bosa_giden} koltuk, {len(bosa_giden_sorular)} soruda israf edildi")
    for soru_metni, kaynaklar in bosa_giden_sorular:
        print(f"    - {soru_metni:<48} {kaynaklar}")
else:
    print("  Yok.")

print(f"\n  {len(sorular)} sorunun {kelime_koltugu_kullanildi} tanesinde"
      f" kelime aramasi bir koltuk kullandi.")
print()
