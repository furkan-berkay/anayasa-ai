# BELGE KAYIT DEFTERI -- sistemdeki belgelerin TEK dogru kaynagi
#
# NEDEN AYRI DOSYA: bu bilgiye uc taraf ihtiyac duyuyor.
#   src/chunks.py -> PDF'i okurken (yol, okuyucu profili, kimlik)
#   src/embed.py  -> hangi chunk dosyasindan hangi vektor dosyasini uretecek
#   src/arama.py     -> hangi belgeleri birlikte yukleyecek
# Uc kopya cikarmamak icin buraya alindi. (Ayni ders src/atif.py ile de
# alindi: paylasilan bilgi hafif bir ortak modulde durur.)
#
# HAFIF OLMASI SART: sadece "json" kullanir. arama.py'yi import etmez.
#
# YENI BELGE EKLEMEK = BURAYA BIR SATIR EKLEMEK.
# Betiklerin govdesi hangi belgeyi isledigini bilmez, sadece bu defteri okur.

import json

# Yazi tipi adlari. Okuyucu profilleri bunlari kullaniyor.
FONT_DUZ          = "TimesNewRomanPSMT"
FONT_KALIN        = "TimesNewRomanPS-BoldMT"
FONT_ITALIK       = "TimesNewRomanPS-ItalicMT"
FONT_KALIN_ITALIK = "TimesNewRomanPS-BoldItalicMT"

# HIYERARSI SEVIYELERI -- (ANAHTAR KELIME, kayit alani), genisten dara dogru.
#
# NEDEN VERI, NEDEN KOD DEGIL: okuyucu once iki seviyeyi KODA GOMULU biliyordu
# (metin.endswith("KISIM") / endswith("BÖLÜM")). Medeni Kanun'da dort seviye
# var -- KITAP 4, KISIM 10, BOLUM 27, AYIRIM 61 -- ve tanimadigi 65 kalin satir
# madde basligi sanilirdi. Seviyeler profile tasindi; besinci bir seviyeli
# belge gelirse kod degil defter degisir.
SEVIYE_KISIM_BOLUM = (("KISIM", "kisim"), ("BÖLÜM", "bolum"))
SEVIYE_DORT = (("KİTAP", "kitap"), ("KISIM", "kisim"),
               ("BÖLÜM", "bolum"), ("AYIRIM", "ayirim"))

# HER KAYITTA BUTUN ALANLAR BULUNUR, kullanilmayan bos string. Sebep:
# arama.yukle() butun belgeleri TEK listeye yigiyor; sema belgeden belgeye
# degisirse okuyan kod her alan icin .get() yazmak zorunda kalir.
HIYERARSI_ALANLARI = ("kitap", "kisim", "bolum", "ayirim")

BELGELER = {
    "anayasa": {
        "kisa_ad": "Anayasa",              # kaynak etiketinde gorunen ad
        "belge_turu": "anayasa",
        "belge_no": "2709",                # KIMLIGIN ILK PARCASI -- benzersiz
        "belge_adi": "Türkiye Cumhuriyeti Anayasası",
        "ustunluk": 1,                      # norm hiyerarsisi: kucuk = ustun
        "pdf": "data/raw/anayasa.pdf",
        "chunk": "data/processed/chunks.jsonl",
        "vektor": "data/processed/embeddings.npy",
        "profil": {
            "baslik_fontu": FONT_ITALIK,    # kenar basliklari italik
            "bolum_adi_fontu": FONT_KALIN_ITALIK,   # "Kisinin Haklari ve Odevleri"
            "baslik_numarali": True,        # "I. Devletin sekli", "A. Basin..."
            "seviyeler": SEVIYE_KISIM_BOLUM,
            "kesme_isaretleri": ("İŞLENEMEYEN HÜKÜMLER",),
        },
        "beklenen": {"toplam": 198, "normal": 177, "gecici": 21, "mulga": 25},
    },
    "basin": {
        "kisa_ad": "Basın Kanunu",
        "belge_turu": "kanun",
        "belge_no": "5187",
        "belge_adi": "Basın Kanunu",
        "ustunluk": 2,                      # Anayasa'nin ALTINDA
        "pdf": "data/raw/basin_kanunu.pdf",
        "chunk": "data/processed/basin_chunks.jsonl",
        "vektor": "data/processed/basin_embeddings.npy",
        "profil": {
            # Bu kanunda basliklar KALIN, italik degil (olculdu: 552 duz,
            # 147 kalin, 22 italik satir parcasi). Kalin ayni zamanda madde
            # baslangicinin fontu -- ayirt eden sey madde desenine uyup uymamak.
            "baslik_fontu": FONT_KALIN,
            "bolum_adi_fontu": None,        # hiyerarsi yok, kullanilmiyor
            # Basliklar duz kelime: "Amaç ve kapsam", "Tanımlar".
            "baslik_numarali": False,
            "seviyeler": (),                # bu kanunda hiyerarsi YOK
            # mevzuat.gov.tr kanun PDF'lerinin sonundaki degisiklik tablosu.
            "kesme_isaretleri": ("EK VE DEĞİŞİKLİK GETİREN MEVZUATIN",),
        },
        # Son sayfadaki degisiklik tablosundan okundu: Ek Madde 1-8 var.
        "beklenen": {"toplam": 44, "normal": 32, "ek": 8, "gecici": 4},
    },
    "is": {
        "kisa_ad": "İş Kanunu",
        "belge_turu": "kanun",
        "belge_no": "4857",
        "belge_adi": "İş Kanunu",
        "ustunluk": 2,                      # Anayasa'nin ALTINDA
        "pdf": "data/raw/is_kanunu.pdf",
        "chunk": "data/processed/is_chunks.jsonl",
        "vektor": "data/processed/is_embeddings.npy",
        "profil": {
            # UCUNCU BICIM: ne Anayasa'ya ne Basin Kanunu'na tipatip benziyor.
            # Olculdu (11.5 punto ustu satir parcasi):
            #   Anayasa      duz 2305, kalin 392, italik 346, kalin-italik 26
            #   Basin Kanunu duz  552, kalin 147, italik  22
            #   Is Kanunu    duz 1905, kalin 477, italik  93, kalin-italik YOK
            #
            # Basliklar KALIN (Basin Kanunu gibi).
            "baslik_fontu": FONT_KALIN,
            # AMA BOLUM VAR (Anayasa gibi) -- ve bolum adi da KALIN.
            # Anayasa'da bolum adi kalin-italikti, o yuzden ayirt ediliyordu.
            # Burada bolum adi ile madde basligi AYNI yazi tipinde. Ayirt eden
            # sey SIRA: "BIRINCI BOLUM" satirindan hemen sonraki kalin satir
            # bolumun adidir; ondan sonrakiler madde basligidir.
            "bolum_adi_fontu": FONT_KALIN,
            "baslik_numarali": False,       # "Amaç ve kapsam", "Tanımlar"
            "seviyeler": SEVIYE_KISIM_BOLUM,   # 9 BOLUM var, KISIM yok
            "kesme_isaretleri": ("EK VE DEĞİŞİKLİK GETİREN MEVZUATIN",),
        },
        # IKI BAGIMSIZ KAYNAKTAN dogrulandi:
        #   (a) kanun metnindeki madde baslangiclari
        #   (b) PDF sonundaki degisiklik tablosu (Ek Madde 1-3, Gecici ...12)
        # normal 1-122 (eksik yok), ek 1-3, gecici 1-12.
        "beklenen": {"toplam": 137, "normal": 122, "ek": 3, "gecici": 12},
    },
    "medeni": {
        "kisa_ad": "Medeni Kanun",
        "belge_turu": "kanun",
        "belge_no": "4721",
        "belge_adi": "Türk Medeni Kanunu",
        "ustunluk": 2,                      # Anayasa'nin ALTINDA
        "pdf": "data/raw/medeni_kanun.pdf",
        "chunk": "data/processed/medeni_chunks.jsonl",
        "vektor": "data/processed/medeni_embeddings.npy",
        "profil": {
            # DORDUNCU BICIM. Olculdu (11.5 punto ustu satir parcasi):
            #   duz 4887, kalin 2712, italik 4
            # Kalin sayisi digerlerinin kat kat ustunde cunku hiyerarsi DORT
            # seviyeli: her seviye satiri + her seviye ADI + her madde basligi.
            "baslik_fontu": FONT_KALIN,
            # Seviye adi ile madde basligi AYNI fontta (Is Kanunu gibi).
            # Ayirt eden sey SIRA: "... KITAP/KISIM/BOLUM/AYIRIM" satirindan
            # hemen sonraki kalin satir o seviyenin adidir.
            "bolum_adi_fontu": FONT_KALIN,
            # Basliklar numarali: "A. Bosanma sebepleri", "I. Zina" (Anayasa gibi)
            "baslik_numarali": True,
            "seviyeler": SEVIYE_DORT,
            # TMK'da tablodan ONCE "ISLENEMEYEN HUKUMLER" bolumu var; ilk
            # eslesen isarette kesiliyor, bu yuzden ikisi de listede.
            "kesme_isaretleri": ("İŞLENEMEYEN HÜKÜMLER",
                                 "EK VE DEĞİŞİKLİK GETİREN MEVZUATIN"),
        },
        # PDF metnindeki madde baslangiclarindan sayildi: normal 1-1030, hic
        # bosluk yok; Ek Madde yok; Gecici Madde 1 tane.
        "beklenen": {"toplam": 1031, "normal": 1030, "ek": 0, "gecici": 1},
    },
}

TUR_ADLARI = {"gecici": "Geçici Madde", "ek": "Ek Madde", "madde": "Madde"}

# "Anayasa" -> "2709".  Serbest metinde gecen belge adini kimlige cevirmek icin.
AD_NO = {b["kisa_ad"]: b["belge_no"] for b in BELGELER.values()}


def kimlik(kayit):
    """Bir maddenin KIMLIGI: (belge_no, tur, madde_no)

    NEDEN UCLU: kimlik once sadece numaraydi (19), yetmedi -- "Gecici Madde 7"
    ile "Madde 7" karisti, cifte cikti (tur, numara). Iki belge olunca cift de
    yetmiyor: ("madde", 19) hangi kanunun 19'u? Ucluye cikti.

    Ayni hata her katmanda tekrarliyor: kimlik, ayirt edilmesi gereken her
    boyutu tasimak zorunda. Eksik kimlik = sessizce karisan veri.
    """
    return (kayit["belge_no"], kayit["tur"], kayit["madde_no"])


def kimlik_metni(kmlk):
    """Kimligi dosyaya yazilabilir metne cevirir: ('2709','madde',19) -> '2709:madde:19'

    JSON kume/demet bilmez, sadece liste ve metin bilir. Kayit dosyalarinda ve
    gold set'te kimligi metin olarak tutuyoruz.
    """
    return ":".join(str(p) for p in kmlk)


def metinden_kimlik(metin):
    """'2709:madde:19' -> ('2709', 'madde', 19)

    IKILI KIMLIK ESKI BICIM. Tek belge doneminde kayitlar 'madde:19' diye
    yaziliyordu; belge_no yoktu cunku tek belge vardi. O dosyalar hala
    duruyor (eval/cevaplar_*.jsonl, 7-12 Eylul). Burasi onlarda
    ValueError ile cokuyordu -- ciplak yigin dokumu, ne oldugu belirsiz.
    Hata mesaji, okuyana NE YAPACAGINI soylemeli.
    """
    parcalar = metin.split(":")
    if len(parcalar) != 3:
        raise ValueError(
            f"Kimlik uclu olmali (belge_no:tur:no), gelen: {metin!r}.\n"
            f"Iki parcali kimlik ESKI bicimdir -- tek belge doneminden "
            f"(7-12 Eylul) kalan kayit dosyalari boyledir.\n"
            f"O dosyalar goc ettirilmedi; 'madde:19' = '2709:madde:19' "
            f"(hepsi Anayasa donemi, kanitlandi).")
    belge_no, tur, no = parcalar
    return (belge_no, tur, int(no))


def kaynak_etiketi(kisa_ad, tur, madde_no):
    """Kullaniciya ve modele gosterilen ad: 'Anayasa Madde 17'

    Belge adi SART: model cevabinda hangi kanunun maddesi oldugu gorunmezse
    okuyan kisi yanlis kanuna bakar. Bu etiket embed_metni'ne de girdigi icin
    anlam aramasi da belgeleri ayirt edebiliyor.
    """
    return f"{kisa_ad} {TUR_ADLARI[tur]} {madde_no}"


def anilan_adi(anilan):
    """Cevapta anilan bir referansi okunur bir ada cevirir.

    ("2709","madde",19) -> "Anayasa Madde 19"
    (None,  "madde",19) -> "Madde 19"          <- belge adi yazilmamis

    NEDEN BURADA: bu ad hem src/sor.py hem src/arayuz.py
    tarafindan basiliyor. Iki kopya olsaydi sessizce ayrilirlardi -- bugun
    cevap katmaninda tam bu yasandi (bkz. src/cevap.py dosya basi).
    """
    belge_no, tur, no = anilan
    ad = f"{TUR_ADLARI[tur]} {no}"
    if belge_no is None:
        return ad
    kisa = next(b["kisa_ad"] for b in BELGELER.values() if b["belge_no"] == belge_no)
    return f"{kisa} {ad}"


def dusende_var_mi(anilan, dusenler):
    """Cevapta anilan bir referans, atif siniri yuzunden DUSURULEN madde mi?

    anilan   : (belge_no|None, tur, no)
    dusenler : {(belge_no, tur, no), ...}  -- arama.DUSEN_ATIFLAR hedefleri

    NEDEN BURADA: ayni yuklem hem src/arayuz.py'de (turuncu/kirmizi rozet)
    hem src/sor.py'de (terminal ciktisi) lazim. Iki kopya yazilsaydi
    SESSIZCE ayrilirlardi -- bu projede tam olarak bu iki kez yasandi
    (madde deseninin uc kopyasi, sistem talimatinin dort kopyasi).

    NEDEN cozumle()'ye EKLENMEDI: cozumle()'nin dort durumu olcum katmaninin
    da sozlesmesi (eval/puanlama.py). Oraya besinci bir durum eklemek,
    arayuz duzeltmesi ugruna olcumun anlamini degistirmek olurdu.

    belge_no None ise "hangi belge oldugu yazilmamis" demek; o zaman
    numara ve tur tutuyorsa yeter.
    """
    belge_no, tur, no = anilan
    return any(d[1] == tur and d[2] == no
               and (belge_no is None or d[0] == belge_no)
               for d in dusenler)


def kisa_adlar():
    """Bilinen belge adlari -- serbest metinde belge tespiti icin."""
    return tuple(b["kisa_ad"] for b in BELGELER.values())


def chunklari_oku(anahtarlar=None):
    """Secili belgelerin chunk kayitlarini SIRAYLA okur, tek liste dondurur.

    Sira onemli: vektor dosyalari da ayni sirada birlestirilecek. Kayit i,
    vektor satiri i olmak zorunda.
    """
    kayitlar = []
    for anahtar in (anahtarlar or BELGELER):
        yol = BELGELER[anahtar]["chunk"]
        with open(yol, encoding="utf-8") as dosya:
            kayitlar.extend(json.loads(satir) for satir in dosya if satir.strip())
    return kayitlar


def cozumle(anilan, gonderilenler):
    """Cevapta anilan bir referansi, gonderilen kaynaklarla eslestirir.

    anilan        : (belge_no|None, tur, no)   -- belge_no None ise metin
                    hangi belgeyi kastettigini soylememis
    gonderilenler : {(belge_no, tur, no), ...} -- modele verilen kaynaklar

    Doner: (durum, eslesen_kimlikler)
        "dogru"       -> belge adi YAZILMIS ve o kaynak gonderilmis  (kesin)
        "tek_eslesme" -> belge adi yazilmamis, uyan tek kaynak var    (TAHMIN)
        "belirsiz"    -> belge adi yazilmamis, birden fazla kaynak uyuyor
        "yok"         -> hicbir kaynakla eslesmedi

    NEDEN "belirsiz" ayri bir durum: tek belge varken bu soru hic yoktu.
    Iki belgede model "Madde 19" yazip hangi kanun oldugunu soylemezse,
    okuyan kisi yanlis kanuna bakabilir. Bunu "dogru" saymak, olmayan bir
    kesinligi varmis gibi gostermek olur; "yok" saymak da modeli haksiz
    suclamak olur. Ucuncu bir kutu gerekiyor.
    (Ayni ilke: "uydurma atif" -> "dogrulanamayan atif" isim degisikligi.)
    """
    belge_no, tur, no = anilan
    if belge_no is not None:
        kmlk = (belge_no, tur, no)
        return ("dogru", [kmlk]) if kmlk in gonderilenler else ("yok", [])

    eslesenler = sorted(g for g in gonderilenler if g[1] == tur and g[2] == no)
    if not eslesenler:
        return ("yok", [])
    # TEK eslesme bile olsa "dogru" DEMIYORUZ.
    # Yasandi: model "Anayasa'nin 1, 2 ve 3. maddeleri" yazdi, desen belge
    # adini kaciridi, kaynaklarda o numaradan tek tane vardi (Basin Kanunu
    # Madde 1) ve kontrol onu ONAYLADI. Kendinden emin sekilde yanlis madde.
    # Tek eslesme bir TAHMINDIR; tahmini kesinlik gibi gostermek, olcumun
    # butun degerini yok eder.
    return ("tek_eslesme", eslesenler) if len(eslesenler) == 1 else ("belirsiz", eslesenler)
