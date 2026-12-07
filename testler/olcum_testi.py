# OLCUM ZINCIRI DUMAN TESTI -- API'siz, parasiz, aninda
#
# NEDEN VAR: eval/cevap_puani.py once 69 soruyu yapay zekaya sorar
# (para + dakikalar), SONRA puanlar. Puanlama asamasindaki bir uyumsuzluk
# butun o isi copo atiyor.
#
# 12 Eylul'de tam bu yasandi: eval/03 kayda IKILI kimlik yaziyordu
# ("madde:34"), puanlama.py UCLU bekliyordu ("2709:madde:34"). Betik
# calistirilsa 69 istegin tamamini gonderip parayi harcadiktan sonra
# ValueError ile cokerdi. Bes gundur boyleydi ve kimse gormemisti --
# cunku betik hic calistirilmamisti.
#
# BU TEST NEYI KORUR: eval/03'un URETTIGI kayit bicimi ile eval/puanlama.py'nin
# BEKLEDIGI kayit biciminin ayni kalmasini. Ikisi iki ayri dosyada tanimli;
# aralarinda sozlesme var ama onu kontrol eden bir sey yoktu.
#
# Kullanim: uv run python testler/olcum_testi.py
#           cikis kodu 0 = hepsi gecti, 1 = en az biri kaldi

import ast
import glob
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "eval")
import belgeler                    # noqa: E402
import cevap                       # noqa: E402
import puanlama                    # noqa: E402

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
        print(f"           beklenen: {beklenen}")
        print(f"           gelen   : {gelen}")


def kontrol_caliyor(ad, is_):
    """Cagri PATLAMADAN bitmeli. Patlarsa hatayi yazar."""
    global gecen, kalan
    try:
        sonuc = is_()
        gecen += 1
        print(f"  ok     {ad}")
        return sonuc
    except Exception as hata:
        kalan += 1
        print(f"  KALDI  {ad}")
        print(f"           {type(hata).__name__}: {hata}")
        return None


# --- Sahte kayitlar. eval/03'un yazdigi bicimin AYNISI olmali. -----------
# Kimlikler belgeler.kimlik_metni() ile uretiliyor -- elle "2709:madde:26"
# yazsaydik, bicim degistiginde test de yanlis bicimi korumaya devam ederdi.
def kimlik_metni(belge_no, tur, no):
    return belgeler.kimlik_metni((belge_no, tur, no))


KAYITLAR = [
    {   # dogru atif + aktarilmis atif (Madde 28 metni 26 ve 27'ye atif yapar)
        "soru": "Basın özgürlüğü hangi maddede?",
        "tur": "kolay",
        "beklenen": [kimlik_metni("2709", "madde", 28)],
        "gonderilen": [kimlik_metni("2709", "madde", 28)],
        "cevap": "Anayasa Madde 28 basın hürriyetini düzenler. "
                 "Sınırlanmasında Anayasa Madde 26 ve Madde 27 uygulanır.",
        "model": "sahte-model",
        "arama": {"embed_modeli": "sahte"},
        "cevap_ayari": cevap.ayarlar(),
        "gold": {"soru_sayisi": 3, "ozet": "sahte"},
    },
    {   # cevabi yok -> "bilmiyorum" dogru davranis
        "soru": "Kedi beslemek hangi maddede?",
        "tur": "cevabi_yok",
        "beklenen": [],
        "gonderilen": [kimlik_metni("2709", "madde", 1)],
        "cevap": "Verilen metinlerde bu konuda hüküm bulamadım.",
        "model": "sahte-model",
        "arama": {"embed_modeli": "sahte"},
        "cevap_ayari": cevap.ayarlar(),
        "gold": {"soru_sayisi": 3, "ozet": "sahte"},
    },
    {   # kaynaksiz atif -> ALARM: gonderilmeyen ve atif da edilmeyen madde
        "soru": "Grev hakkı hangi maddede?",
        "tur": "kolay",
        "beklenen": [kimlik_metni("2709", "madde", 54)],
        "gonderilen": [kimlik_metni("2709", "madde", 54)],
        "cevap": "Anayasa Madde 54 grev hakkını düzenler. "
                 "Ayrıca Anayasa Madde 177 de ilgilidir.",
        "model": "sahte-model",
        "arama": {"embed_modeli": "sahte"},
        "cevap_ayari": cevap.ayarlar(),
        "gold": {"soru_sayisi": 3, "ozet": "sahte"},
    },
]

METINLER = {
    ("2709", "madde", 28): "Basın hürdür, sansür edilemez. Basın hürriyetinin "
                           "sınırlanmasında, Anayasanın 26 ve 27 nci maddeleri "
                           "hükümleri uygulanır.",
    ("2709", "madde", 1): "Türkiye Devleti bir Cumhuriyettir.",
    ("2709", "madde", 54): "Toplu iş sözleşmesinin yapılması sırasında, "
                           "uyuşmazlık çıkması halinde işçiler grev hakkına sahiptir.",
}

print("KAYIT BICIMI SOZLESMESI  --  eval/03 yazar, eval/puanlama.py okur")

sonuc = kontrol_caliyor("uclu kimlikli kayitlar puanlanabiliyor",
                        lambda: puanlama.topla(KAYITLAR, METINLER))

if sonuc:
    kontrol("dogru atif 2/2",
            (sonuc["dogru_atif"], sonuc["olculebilir"]), (2, 2))
    kontrol("bilmiyorum durustlugu 1/1",
            (sonuc["bilmiyorum_dogru"], sonuc["bilmiyorum_toplam"]), (1, 1))
    kontrol("aktarilmis atif yakalandi (Madde 26/27)",
            sonuc["aktarilmis_sayisi"], 1)
    kontrol("kaynaksiz atif yakalandi (Madde 177)",
            sonuc["kaynaksiz_sayisi"], 1)

print()
print("ESKI BICIM REDDEDILIYOR MU")

# 7 Eylul oncesi kayitlarda kimlik IKILI idi ("madde:34"). Bu bicim
# puanlanamaz; onemli olan ANLASILIR bir sebeple durmasi.
eski_kayit = dict(KAYITLAR[0], gonderilen=["madde:28"])
try:
    puanlama.topla([eski_kayit], METINLER)
    print("  KALDI  ikili kimlik sessizce kabul edildi -- bu bir tuzaktir")
    kalan += 1
except Exception as hata:
    gecen += 1
    print(f"  ok     ikili kimlik durduruyor ({type(hata).__name__})")

print()
print("ISIM GOLGELENMESI  --  ithal edilen modulun uzerine yazilmis mi")

# 12 Eylul'de yasandi: eval/03 hem "import cevap" yapiyordu hem de dongude
# "cevap = yanit...content" yaziyordu. Atama MODUL DUZEYINDE oldugu icin
# ithal edilen modul bir metne donustu ve bir sonraki cevap.sor() cagrisi
# AttributeError verdi -- API parasi harcandiktan SONRA.
#
# Fonksiyon icindeki ayni isim zararsizdir (kendi kapsami var); tehlikeli
# olan yalniz modul duzeyi atamalar. O yuzden fonksiyon govdelerine inmiyoruz.
def _modul_duzeyi_atamalar(dugumler, toplanan):
    for d in dugumler:
        if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(d, ast.Assign):
            for hedef in d.targets:
                if isinstance(hedef, ast.Name):
                    toplanan.add(hedef.id)
        elif isinstance(d, (ast.For, ast.AsyncFor)) and isinstance(d.target, ast.Name):
            toplanan.add(d.target.id)
        for alan in ("body", "orelse", "finalbody", "handlers"):
            alt = getattr(d, alan, None)
            if isinstance(alt, list):
                _modul_duzeyi_atamalar(alt, toplanan)


def golgelenenler(yol):
    agac = ast.parse(open(yol, encoding="utf-8").read())
    ithal = set()
    for d in ast.walk(agac):
        if isinstance(d, ast.Import):
            ithal |= {(a.asname or a.name).split(".")[0] for a in d.names}
        elif isinstance(d, ast.ImportFrom):
            ithal |= {a.asname or a.name for a in d.names}
    atananlar = set()
    _modul_duzeyi_atamalar(agac.body, atananlar)
    return sorted(ithal & atananlar)


for yol in sorted(glob.glob("src/*.py") + glob.glob("eval/*.py") + glob.glob("testler/*.py")):
    kontrol(f"{yol}", golgelenenler(yol), [])


# --- DUSEN ATIF YUKLEMI -------------------------------------------------
# src/arayuz.py (turuncu/kirmizi rozet) ve src/sor.py ([SINIR DOLDU] /
# [DOGRULANAMADI]) ayni yuklemi kullaniyor. Yanlis olursa iki on yuz birden
# modeli HAKSIZ sucluyor ya da gercek bir uydurmayi aklıyor.
# BELGE AYRIMI SART: dusurulen "Is Kanunu Madde 74" iken cevapta
# "Anayasa Madde 74" anilmissa bu BASKA bir maddedir, aklanmamali.
DUSENLER = {("4857", "madde", 74), ("4857", "madde", 21)}

kontrol("dusen: ayni belge ayni numara -> evet",
        belgeler.dusende_var_mi(("4857", "madde", 74), DUSENLER), True)
kontrol("dusen: belge adi yazilmamis -> evet",
        belgeler.dusende_var_mi((None, "madde", 74), DUSENLER), True)
kontrol("dusen: BASKA belgenin ayni numarasi -> hayir",
        belgeler.dusende_var_mi(("2709", "madde", 74), DUSENLER), False)
kontrol("dusen: listede olmayan numara -> hayir",
        belgeler.dusende_var_mi(("4857", "madde", 99), DUSENLER), False)
kontrol("dusen: tur farkli (gecici) -> hayir",
        belgeler.dusende_var_mi(("4857", "gecici", 74), DUSENLER), False)

# --- YAZIM DUZELTME ------------------------------------------------------
# NEDEN BURADA: duzeltici "tanimadigim kelimeyi en yakinina cevir" diye
# calisiyor. Yanlis ayarlanirsa CALISAN sorgulari bozar -- 7 Aralik'ta
# olculdu: onek kurali olmadan "evime" -> "cevirme" oluyordu ve 1. sirada
# bulunan bir soru tamamen kayboluyordu. Bu dort kontrol o davranisi
# dondurup birakiyor.
#
# import arama ~2,2 sn suruyor (numpy + sentence-transformers). Bu dosyanin
# geri kalani aninda; bedeli bilerek odeniyor cunku korudugu sey degerli.
import arama                       # noqa: E402

DAGARCIK = {"bosanma", "davasinda", "verilir", "nafaka", "mulkiyet",
            "madde", "hangi", "teminat", "cevirme", "bosanmada"}

kontrol("yazim: bilinmeyen kelime duzeltilir",
        arama.yazimi_duzelt("nafka odemek", DAGARCIK).split()[0], "nafaka")

kontrol("yazim: dagarcikta OLAN kelimeye dokunulmaz",
        arama.yazimi_duzelt("hangi madde", DAGARCIK), "hangi madde")

# ONEK KURALI: "evime" dagarcikta yok ve "cevirme"ye yeterince benziyor,
# ama ilk harfi tutmuyor -> dokunulmamali. Bu kural olmadan 7 Aralik'ta
# "Polis izinsiz evime girebilir mi?" sorusu 1. siradan kayba gecmisti.
kontrol("yazim: ilk harf tutmuyorsa duzeltilmez",
        arama.yazimi_duzelt("evime", DAGARCIK), "evime")

# Noktalama ve buyuk harf korunmali: ara() sorguyu yonlendirme icin de
# okuyor ("Madde 19 ne diyor?"). Sorguyu parcalayip yeniden kurmak onu bozar.
kontrol("yazim: noktalama ve rakam korunur",
        arama.yazimi_duzelt("Madde 19 hangi?", DAGARCIK), "Madde 19 hangi?")

print()
print(f"SONUC: {gecen} gecti, {kalan} kaldi")
sys.exit(1 if kalan else 0)
