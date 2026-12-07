# ATIF DESENI -- hukuk metninde baska maddeye yapilan gondermeler
#
# NEDEN AYRI DOSYA: bu bilgiye iki taraf ihtiyac duyuyor.
#   src/arama.py     -> bulunan maddenin atif ettigi maddeleri de kaynak yapar
#   eval/puanlama.py -> modelin andigi bir madde, gonderilen kaynagin metninde
#                       atif olarak geciyor mu diye kontrol eder
# Ucuncu bir kopya cikarmamak icin ortak bilgi buraya alindi.
# ("Kendini tekrar etme" kuralinin asil anlami: bilginin tek dogru kaynagi olsun.)
#
# HAFIF OLMASI SART: sadece "re" kullanir, baska hicbir sey import etmez.
# eval/yeniden_puanla.py bunu import edecek ve o betigin "anlik ve bedava"
# ozelligi korunmali. arama.py'yi import etseydi torch + sentence-transformers
# de yuklenirdi (saniyeler) -- hicbir isine yaramayan bir agirlik.
#
# BU DOSYADA IKI FARKLI LEHCE VAR. Karistirmak sessiz hataya yol acar:
#
#   hedefler(metin)  -> HUKUK METNI lehcesi. Madde metinlerindeki gondermeler:
#                       "Anayasanin 1 inci, 2 nci ve 3 uncu maddeleri"
#                       Turkce sira ekini yalniz SONDAKINE koyar; zincirlemeyi bilir.
#   anilan(metin)    -> SERBEST METIN lehcesi. Insanin/modelin yazdigi bicimler:
#                       "Madde 28", "3. maddesi", "28 inci madde", "Gecici Madde 7"
#
# Ayni metne uygulanirlarsa FARKLI sonuc verirler ve ikisi de dogrudur:
#   "1 inci, 2 nci ve 3 uncu maddeleri"
#       hedefler: {("madde",1), ("madde",2), ("madde",3)}      anilan: {3}
# Cunku hukuk metni eki sondakine koyar, insan koymaz. Iki ayri is, iki ayri desen.
#
# KULLANANLAR:
#   hedefler / harita_kur -> src/arama.py (atif takibi), eval/puanlama.py (aktarilmis atif)
#   anilan                -> eval/puanlama.py (cevapta anilan maddeler),
#                            src/arama.py (sorgu yonlendirme -- madde 4)

import re

import belgeler

# Turkce sira eki. "26 ve 27 nci maddeleri" -> eki sadece 27 tasiyor.
_EK = r"(?:nci|ncı|inci|ıncı|uncu|üncü)"
# ++ ve *+ SAHIPLENICI: aldigini geri vermez. Normal + ile "3, 8, 12 ... 80 ve
# gecici 6 nci maddeleri" (Is Kanunu Madde 10) 70 SANIYE suruyordu: "gecici"
# zinciri kirinca motor 26 sayinin her bolunme ihtimalini deniyordu (ustel).
# Geri verme burada hicbir ise yaramiyor -- rakamdan sonra rakam beklenmiyor.
# Olculdu: 70.36 sn -> 0.0001 sn, 379 maddenin hicbirinde sonuc degismedi.
# ONEK: atifin hedefi her zaman NORMAL madde degil. Veride uc tur var:
# madde 331, gecici 37, ek 11. "gecici 6 nci maddeleri" gecici maddeye atiftir.
# Bu kelimeler zincirin ICINDEN gecebilmeli -- yoksa zincir kirilir ve o ana
# kadarki BUTUN sayilar kaybolur. Yasandi: Is Kanunu Madde 10, 26 atif -> 1.
_ONEK = r"(?:[Gg]eçici|[Ee]k)"
ATIF_DESENI = re.compile(
    rf"((?:(?:{_ONEK}\s+)?\d++\s*+(?:{_EK})?\s*+(?:,|ve)?\s*+)+){_EK}?\s*madde")

# Zinciri parcalara ayirir: "3, 8 ve gecici 6" -> [("",3), ("",8), ("gecici",6)]
# NEDEN AYRI DESEN: tekrarlanan bir grubun icindeki yakalama grubu sadece SON
# tekrari saklar. Zincirin tamamini group(1) ile alip burada yeniden okuyoruz.
_PARCA = re.compile(rf"(?:({_ONEK})\s+)?(\d+)")
_ONEK_TUR = {"geçici": "gecici", "ek": "ek"}

def hedefler(metin):
    """Metinde atif yapilan maddeler: {(tur, numara), ...}

    Tur, UCLU kimligin ortasidir (bkz. belgeler.kimlik): madde | gecici | ek.
    Belge_no burada YOK cunku atif belge icinde kalir; onu cagiran ekler.

    'Anayasanin 26 ve 27 nci maddeleri uygulanir.'
        -> {("madde", 26), ("madde", 27)}
    'Bu Kanunun 3, 8 ve gecici 6 nci maddeleri'
        -> {("madde", 3), ("madde", 8), ("gecici", 6)}
    """
    sonuc = set()
    for eslesme in ATIF_DESENI.finditer(metin):
        for onek, sayi in _PARCA.findall(eslesme.group(1)):
            sonuc.add((_ONEK_TUR.get(onek.lower(), "madde"), int(sayi)))
    return sonuc


def harita_kur(kayitlar):
    """Hangi madde hangi maddelere atif yapiyor.

    {(belge_no, tur, no) -> {(belge_no, hedef_tur, hedef_no), ...}}

    ATIF BELGE ICINDE KALIR. Basin Kanunu'nun metnindeki "5 inci ve 6 nci
    maddeler" O KANUNUN maddeleri, Anayasa'nin degil. Hedefin belge_no'su
    kaynagin belge_no'su ile ayni olmak zorunda -- yoksa iki kanun sessizce
    birbirine baglanir ve kimse fark etmez.

    Maddenin kendi numarasi atilir: "bu madde 21/1/2017 tarihinde..." gibi
    cumleler maddeyi kendisine atif yapiyor gosterir, anlamsiz.
    """
    harita = {}
    for kayit in kayitlar:
        bulunan = hedefler(kayit["metin"])
        # Kendine atif: artik TUR ile birlikte atiliyor. Eskiden sadece normal
        # maddelerde yapiliyordu (tur bilgisi yoktu); Gecici Madde 7'nin metninde
        # gecen "7 nci madde" kendisi sanilip atilamiyordu.
        bulunan.discard((kayit["tur"], kayit["madde_no"]))
        if bulunan:
            kmlk = (kayit["belge_no"], kayit["tur"], kayit["madde_no"])
            harita[kmlk] = {(kayit["belge_no"], tur, n) for tur, n in bulunan}
    return harita


# ---------------------------------------------------------------------
# SERBEST METIN LEHCESI -- insanin veya modelin yazdigi madde referanslari
# ---------------------------------------------------------------------
# Iki belge oldugundan beri "Madde 19" TEK BASINA yetmiyor: hangi kanunun
# 19'u? Desen artik basta gecebilecek belge adini da yakaliyor:
#   "Anayasa Madde 19"        -> ("2709", "madde", 19)
#   "Basın Kanunu Madde 3"    -> ("5187", "madde", 3)
#   "Madde 19"                -> (None,   "madde", 19)   <- BELIRSIZ
# None donmesi bir hata degil, bir BILGI: metin hangi belgeyi kastettigini
# soylememis. Cagiran bununla ne yapacagina kendi karar verir.
#
# \b(?![/.]\d) -> sayinin ardindan tarih geliyorsa MADDE SAYMA.
# "bu madde 21/1/2017 tarihinde..." cumlesinde 21 bir madde numarasi degil.
# Belge adindan sonra TURKCE EK gelebilir ve gelmesi cok olagan:
#   "Anayasa'nın 1, 2 ve 3. maddeleri"   "Anayasanın 26 nci maddesi"
#   "Basın Kanunu'nun 3. maddesi"
# Ek yakalanmazsa belge adi da yakalanmaz ve referans BELIRSIZ kalir.
# Yasandi: model "Anayasa'nın 1, 2 ve 3. maddeleri" yazdi; desen belge adini
# goremedi, kontrol "bu numaradan tek kaynak var" diye Basin Kanunu Madde 1'i
# onayladi. Kendinden emin sekilde YANLIS maddeyi dogruladi.
_BELGE = "|".join(re.escape(ad) for ad in belgeler.AD_NO)
_EK_SON = r"(?:['’´`]?[a-zçğıöşü]{0,6})?"   # 'nin, nın, 'nun, nun...
MADDE_ONDE = re.compile(
    rf"(?:({_BELGE}){_EK_SON}\s+)?(Geçici\s+|Ek\s+)?[Mm]adde\s*['’`]?\s*(\d+)\b(?![/.]\d)")
# KESME ISARETI: "74'uncu madde" ile "74 uncu madde" ayni seydir.
# Modelin yazdigi bicimde kesme isareti COK OLAGAN cunku model, kaynak
# metni sadakatle aktarirken kanunun kendi dilini kullaniyor:
#   "Dogum ve gebelikte bu sure, 74'uncu maddedeki surenin bitiminde baslar."
# Bu desen kesme isaretini gormedigi icin atif kontrolu o atfi SESSIZCE
# atliyordu. Yanlis renkli bir rozetten daha ciddi: rozet yanlissa gorursun,
# atif hic gorunmezse gormezsin.
# MADDE_ONDE zaten kesme isaretini taniyordu ("Madde '19"); burada eksikti.
MADDE_ARKADA = re.compile(
    rf"(?:({_BELGE}){_EK_SON}\s+)?(\d+)\s*['’´`]?\s*"
    rf"(?:nci|ncı|inci|ıncı|uncu|üncü)\s*(?:maddesi|madde)", re.I)
# Noktali yazim: "3. maddesi", "1, 2 ve 3. maddelerinin"
# MADDE_NOKTALI = re.compile(rf"(?:({_BELGE}){_EK_SON}\s+)?((?:\d+\s*(?:,|ve)?\s*)+)\.\s*madde", re.I)

# ++ ve *+ SAHIPLENICI -- ayni kusur ATIF_DESENI'nde de vardi (bkz. yukarisi).
# BURADAKI RISK DAHA BUYUK: anilan() KULLANICININ yazdigi soruda calisiyor
# (src/arama.py: istenen = atif.anilan(soru)). Uzun sayi listesi iceren bir
# soru uygulamayi dakikalarca dondurabilirdi -- hata vermeden.
# Olculdu: 718 metinde (379 madde + 69 soru + 270 model cevabi)
# 30.61 sn -> 0.05 sn, hicbir metinde sonuc degismedi.
MADDE_NOKTALI = re.compile(rf"(?:({_BELGE}){_EK_SON}\s+)?((?:\d++\s*+(?:,|ve)?\s*+)+)\.\s*madde", re.I)

KANUN_PENCERESI = 20   # eslesmeden onceki kac karakterde "Kanun" arayacagiz

_TUR = {"Geçici": "gecici", "Ek": "ek"}


def _no(ad):
    """Yakalanan belge adini belge numarasina cevirir. Ad yoksa None."""
    return belgeler.AD_NO.get(ad.strip()) if ad else None


def anilan(metin):
    """Serbest metinde anilan maddeler: {(belge_no|None, tur, numara), ...}

    Kimlik UCLU: ("2709","madde",19) ile ("5187","madde",19) FARKLI maddeler.
    Belge adi metinde gecmiyorsa ilk parca None olur -- "hangi belge oldugu
    soylenmemis" demek.

    'Anayasa Madde 54 ile 53. maddede gecer.'
        -> {("2709","madde",54), (None,"madde",53)}
    """
    sonuc = set()
    for e in MADDE_ONDE.finditer(metin):
        tur = _TUR.get((e.group(2) or "").strip(), "madde")
        sonuc.add((_no(e.group(1)), tur, int(e.group(3))))
    for e in MADDE_ARKADA.finditer(metin):
        sonuc.add((_no(e.group(1)), "madde", int(e.group(2))))
    # Noktali yazim. AMA "6771 sayili Kanunun 16. maddesi" bir ANAYASA
    # maddesi degil, baska bir kanunun maddesi. Eslesmenin hemen oncesinde
    # "Kanun" geciyorsa saymiyoruz.
    for eslesme in MADDE_NOKTALI.finditer(metin):
        once = metin[max(0, eslesme.start() - KANUN_PENCERESI):eslesme.start()]
        if "anun" in once and not eslesme.group(1):
            continue
        for sayi in re.findall(r"\d+", eslesme.group(2)):
            sonuc.add((_no(eslesme.group(1)), "madde", int(sayi)))
    return sonuc
