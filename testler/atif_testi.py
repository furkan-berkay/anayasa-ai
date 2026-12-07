# ATIF DESENLERI TESTI -- "hala dogru mu?" sorusu
#
# NEDEN eval/ ALTINDA DEGIL: eval/ "ne kadar iyiyiz" diye sorar ve cevabi bir
# SAYIDIR (ilk-5 %98, MRR 0.875). Bu dosya "dogru mu" diye sorar, cevabi
# evet/hayir. Ikisi farkli isler; ayni klasorde durmalari kafa karistirir.
#
# NEDEN VAR -- 12 Eylul'de yasanan iki kusur:
#
#   1) "gecici" kelimesi atif zincirini kiriyordu. Is Kanunu Madde 10'un
#      metninde "3, 8, ... 80 ve gecici 6 nci maddeleri" yaziyor; desen
#      zincir kirilinca ONCEKI BUTUN sayilari kaybediyor ve sadece {6}
#      donduruyordu. 26 atif sessizce kayipti.
#
#   2) Ayni desen bunu yaparken 70 SANIYE harciyordu (ustel geri izleme:
#      26 sayinin her bolunme ihtimalini deniyordu). Ayni kusur MADDE_NOKTALI
#      deseninde de vardi ve orasi KULLANICININ yazdigi soruda calisiyor --
#      uzun sayi listesi iceren bir soru uygulamayi dondurabilirdi.
#
# IKISINI DE HICBIR OLCUM YAKALAMADI. Duzeltmeden once ve sonra ilk-5 62/63,
# MRR 0.875, dogru atif ayni kaldi. Kusur ancak elle bakinca goruldu, ve
# 69 soruluk gold set'te Is Kanunu Madde 10'u getiren TEK SORU YOK (olculdu).
# Yani sinav bu kusuru sormuyordu ve sormaya da devam etmiyor.
#
# SURE TESTININ ESIGI NEDEN 1 SANIYE: hassas olcum icin degil, FELAKETI
# yakalamak icin. Saglikli hali 0.0001 sn, bozuk hali 70 sn. Arada dort
# buyukluk mertebesi var; 1 saniyelik esik makinenin hizindan etkilenmez.
#
# Kullanim: uv run python testler/atif_testi.py
#           cikis kodu 0 = hepsi gecti, 1 = en az biri kaldi

import json
import sys
import time

sys.path.insert(0, "src")
import atif                        # noqa: E402

IS_CHUNK_YOLU = "data/processed/is_chunks.jsonl"
SURE_ESIGI = 1.0                   # saniye -- bkz. dosya basi

gecen = 0
kalan = 0


def kontrol(ad, gelen, beklenen):
    global gecen, kalan
    if gelen == beklenen:
        gecen += 1
        print(f"  ok     {ad}")
    else:
        kalan += 1
        print(f"  KALDI  {ad}")
        print(f"           beklenen: {sorted(beklenen, key=str)}")
        print(f"           gelen   : {sorted(gelen, key=str)}")


def sure_kontrol(ad, saniye):
    global gecen, kalan
    if saniye < SURE_ESIGI:
        gecen += 1
        print(f"  ok     {ad}  ({saniye:.4f} sn)")
    else:
        kalan += 1
        print(f"  KALDI  {ad}  ({saniye:.2f} sn, esik {SURE_ESIGI} sn)")
        print( "           USTEL GERI IZLEME GERI GELMIS OLABILIR:")
        print( "           desende \\d+ ifadesi, tekrarlanan bir grubun icinde")
        print( "           ve sahiplenici (++) degilse bu olur.")


print("HUKUK METNI LEHCESI  --  atif.hedefler() -> {(tur, numara), ...}")

kontrol("basit zincir",
        atif.hedefler("Anayasanın 26 ve 27 nci maddeleri hükümleri uygulanır."),
        {("madde", 26), ("madde", 27)})

kontrol("her sayida ek var",
        atif.hedefler("Anayasanın 1 inci, 2 nci ve 3 üncü maddeleri değiştirilemez."),
        {("madde", 1), ("madde", 2), ("madde", 3)})

# 12 EYLUL REGRESYONU -- bu satir bozulursa 26 atif sessizce kaybolur
kontrol("gecici zincirin ICINDE (12 Eylul)",
        atif.hedefler("Bu Kanunun 3, 8 ve geçici 6 ncı maddeleri uygulanmaz."),
        {("madde", 3), ("madde", 8), ("gecici", 6)})

kontrol("ek madde",
        atif.hedefler("Bu Kanunun ek 3 üncü maddesi saklıdır."),
        {("ek", 3)})

kontrol("tarih madde numarasi degildir",
        atif.hedefler("Bu madde 21/1/2017 tarihinde yürürlüğe girmiştir."),
        set())

print()
print("SERBEST METIN LEHCESI  --  atif.anilan() -> {(belge_no, tur, numara), ...}")

kontrol("belge adi olan ve olmayan birlikte",
        atif.anilan("Anayasa Madde 54 ile 53. maddede geçer."),
        {("2709", "madde", 54), (None, "madde", 53)})

# "6771 sayili Kanunun 16. maddesi" bir ANAYASA maddesi degil
kontrol("baska kanunun maddesi sayilmaz",
        atif.anilan("6771 sayılı Kanunun 16. maddesi uyarınca."),
        set())

# Yasanmis vaka: ek yakalanmazsa belge adi da yakalanmaz ve referans
# belirsiz kalir; kontrol yanlis belgenin maddesini onaylar.
kontrol("belge adi + turkce ek + noktali yazim",
        atif.anilan("Anayasa'nın 1, 2 ve 3. maddeleri değiştirilemez."),
        {("2709", "madde", 1), ("2709", "madde", 2), ("2709", "madde", 3)})

kontrol("iki belgenin ayni numarasi karismaz",
        atif.anilan("İş Kanunu Madde 19 ve Anayasa Madde 19 farklıdır."),
        {("2709", "madde", 19), ("4857", "madde", 19)})

kontrol("gecici madde turu okunur",
        atif.anilan("Geçici Madde 7 hükmü uygulanır."),
        {(None, "gecici", 7)})

# 7 ARALIK VAKASI -- kesme isaretli sira eki.
# Model, kaynak metni sadakatle aktarirken kanunun kendi dilini kullaniyor:
#   "Dogum ve gebelikte bu sure, 74'uncu maddedeki surenin bitiminde baslar."
# MADDE_ARKADA deseni kesme isaretini tanimiyordu ve atif kontrolu bu atfi
# SESSIZCE atliyordu. Arayuzde goruldu, olcum setinde HIC gecmiyordu --
# yani bu kontrol olmadan kusur geri gelse kimse fark etmezdi.
kontrol("kesme isaretli sira eki okunur",
        atif.anilan("Bu süre, 74'üncü maddedeki sürenin bitiminde başlar."),
        {(None, "madde", 74)})

kontrol("kivrik kesme isareti de okunur",
        atif.anilan("İş Kanunu\u2019nun 25\u2019inci maddesi uygulanir."),
        {("4857", "madde", 25)})

# Kesme isareti eklenirken tarih korumasi bozulmamali.
kontrol("tarih hala madde numarasi sayilmiyor",
        atif.anilan("Bu madde 21/1/2017 tarihinde kaldırılmıştır."),
        set())

print()
print("GERCEK REGRESYON VAKASI  --  Is Kanunu Madde 10")

with open(IS_CHUNK_YOLU, encoding="utf-8") as dosya:
    m10 = next(k for k in (json.loads(s) for s in dosya if s.strip())
               if k["tur"] == "madde" and k["madde_no"] == 10)

baslangic = time.perf_counter()
hedefler = atif.hedefler(m10["metin"])
hedefler_suresi = time.perf_counter() - baslangic

baslangic = time.perf_counter()
atif.anilan(m10["metin"])
anilan_suresi = time.perf_counter() - baslangic

kontrol("26 normal + 1 gecici = 27 hedef",
        hedefler,
        {("madde", n) for n in (3, 8, 12, 13, 14, 15, 17, 23, 24, 25, 26, 27,
                                28, 29, 30, 31, 34, 53, 54, 55, 56, 57, 58,
                                59, 75, 80)} | {("gecici", 6)})

sure_kontrol("hedefler() hizli bitiyor", hedefler_suresi)
sure_kontrol("anilan() hizli bitiyor", anilan_suresi)

print()
print(f"SONUC: {gecen} gecti, {kalan} kaldi")
sys.exit(1 if kalan else 0)
