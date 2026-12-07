# PDF -> chunks.jsonl   (Asama 2'nin son urunu)
#
# Font -> anlam eslemesi:
#   duz          -> govde metni
#   kalin        -> madde baslangici / KISIM-BOLUM kelimesi / degisiklikli fikra
#   italik       -> kenar basligi          (SONRAKI maddeye ait)
#   kalin italik -> KISIM veya BOLUM adi
#
# DUZELTME (Ders 4b): 5. sayfadaki bir dipnotun ilk satiri hatali sekilde
# 12 pt + italik dizilmis, bu yuzden kenar basligi sanilip Madde 18'in
# basligina yapisiyordu. Cozum: bir italik satir ancak numaralandirmayla
# BASLIYORSA yeni baslik sayilir; numarasiz satir yalnizca devam satiri
# olabilir (yani zaten baslik biriktiriyorsak).

import json
import re
import sys

import pymupdf

# Belge defteri src/belgeler.py'de -- embed.py ve arama.py de ayni
# defteri okuyor. Uc kopya cikarmamak icin ortak eve alindi.
import belgeler                                          # noqa: E402

secim = sys.argv[1] if len(sys.argv) > 1 else "anayasa"
if secim not in belgeler.BELGELER:
    raise SystemExit(f"Bilinmeyen belge: {secim}. Seçenekler: {list(belgeler.BELGELER)}")
BELGE = belgeler.BELGELER[secim]
PROFIL = BELGE["profil"]
PDF_YOLU = BELGE["pdf"]
CIKTI_YOLU = BELGE["chunk"]
print(f"Belge: {BELGE['belge_adi']}  ({PDF_YOLU} -> {CIKTI_YOLU})\n")

BOYUT_ESIGI = 11.5

# Madde baslangici. "Ek" alternatifi Basin Kanunu icin eklendi: o kanunda
# Ek Madde 1-8 var ve desen onlari tanimadigi icin sekizi de Madde 30'un
# govdesine yapisiyordu (8753 karakterlik bir madde olusmustu).
# Anayasa'da Ek Madde yok, o yuzden bu alternatif Anayasa ciktisini
# degistirmiyor -- md5 ile dogrulandi.
# TIRE ISTEGE BAGLI. Resmi PDF'lerde dizgi hatasi oluyor:
#   "Madde 87 (Mülga: ...)"          -> tire unutulmus
#   "Geçici Madde 12(Ek:...)"        -> parantezden onceki bosluk unutulmus
# Ikisi de Is Kanunu'nda gercek. Tire zorunlu olsa bu iki madde kaybolurdu.
# RISK OLCULDU: tire sarti kalkinca, EK BOLUM KESILDIKTEN SONRA uc belgede de
# fazladan eslesme sayisi -> Anayasa 0, Basin Kanunu 0, Is Kanunu 2 (ve o 2'si
# tam da aradigimiz gercek maddeler). Kesilmeden olculse 15 sahte eslesme
# gorunuyordu; hepsi zaten attigimiz degisiklik tablosundaydi.
# DERS: riski dogru bolgede olc.
MADDE_DESENI = re.compile(r"^(Geçici|Ek)?\s*Madde\s+(\d+)\s*[–—-]?\s*(.*)$")
TUR_ADLARI = {"Geçici": "gecici", "Ek": "ek", None: "madde"}
NOT_DESENI   = re.compile(r"\((?:Değişik|Mülga|Ek)[^)]*\)")

# YENI: gercek kenar basliklari roma rakami / harf / sayi + noktalama ile baslar.
#       Ornek: "I. Devletin sekli", "A. Basin hurriyeti", "XII. Sanatin..."
# Medeni Kanun DORT kademeli numaralandirma kullaniyor: A. -> I. -> 1. -> a.
# Kucuk harf kademesi onceden tanınmıyordu ve 103 madde (%10) basliksiz
# kaliyordu ("b. Evlenme", "c. Ergin kilinma"). Govde satirlari KALIN olmadigi
# icin bu dala hic girmez; eklemek diger belgeleri etkilemiyor (olculdu).
BASLIK_BASI_DESENI = re.compile(
    r"^(?:[IVXLCDM]+|[A-ZÇĞİÖŞÜ]|[a-zçğıöşü]|\d+)\s*[.\-–)]")

def seviye_bul(metin):
    """Satir bir hiyerarsi basligi mi? Oyleyse profildeki SIRASINI dondurur.

    Sira onemli: genisten dara dogru dizili oldugu icin, bir seviye
    yakalandiginda ondan SONRAKI butun seviyeler temizlenebiliyor.
    """
    for sira, (kelime, _) in enumerate(PROFIL["seviyeler"]):
        if metin.endswith(kelime):
            return sira
    return None


def parantez_acik(metin):
    """Metinde kapanmamis parantez var mi?

    Kalin bir satirin BASLIK mi yoksa maddenin DEVAM satiri mi oldugunu
    ayirt etmek icin. Is Kanunu Madde 116'nin metni uc satir ve ucu de
    kalin; devam satirlari baslik sanilip caliniyordu.
    """
    return metin.count("(") > metin.count(")")


# --- 1) PDF'ten (metin, font) ciftlerini cikar ------------------------
satirlar = []
belge = pymupdf.open(PDF_YOLU)
for sayfa in belge:
    for blok in sayfa.get_text("dict")["blocks"]:
        for satir in blok.get("lines", []):
            parcalar = [p for p in satir["spans"] if p["size"] >= BOYUT_ESIGI]
            if not parcalar:
                continue
            metin = "".join(p["text"] for p in parcalar).strip()
            if metin:
                satirlar.append((metin, parcalar[0]["font"]))
belge.close()
print(f"PDF'ten okunan satir : {len(satirlar):>6,}")

# --- 2) Ek bolumu kes ------------------------------------------------
kesildi = False
for sira, (metin, _) in enumerate(satirlar):
    if any(isaret in metin for isaret in PROFIL["kesme_isaretleri"]):
        satirlar = satirlar[:sira]
        print(f"Ek bolum kesildi     : {sira + 1}. satirdan itibaren")
        kesildi = True
        break
if not kesildi:
    print("!! UYARI: ek bolum isareti bulunamadi, hicbir sey kesilmedi")

# --- 3) Durum makinesi: her satiri siniflandir -----------------------
maddeler = []
acik_madde = None
# Seviye basliklari ve adlari. Alanlar belgeler.HIYERARSI_ALANLARI'ndan gelir;
# bir belge sadece bir kismini kullanir, gerisi bos kalir.
seviye = {alan: "" for alan in belgeler.HIYERARSI_ALANLARI}
seviye_adi = {alan: "" for alan in belgeler.HIYERARSI_ALANLARI}
bekleyen_ad = None             # hangi seviyenin ADI bekleniyor
baslik_satirlari = []
reddedilen_baslik = 0          # YENI: kac satir baslik olmaktan reddedildi

for metin, font in satirlar:
    eslesme = MADDE_DESENI.match(metin)

    if eslesme:
        if acik_madde is not None:
            acik_madde["metin"] = " ".join(acik_madde.pop("govde"))
            maddeler.append(acik_madde)

        acik_madde = {
            "tur": TUR_ADLARI[eslesme.group(1)],
            "madde_no": int(eslesme.group(2)),
            "madde_basligi": " ".join(baslik_satirlari),
            **{a: seviye[a] for a in belgeler.HIYERARSI_ALANLARI},
            **{f"{a}_adi": seviye_adi[a] for a in belgeler.HIYERARSI_ALANLARI},
            "govde": [eslesme.group(3)] if eslesme.group(3) else [],
        }
        baslik_satirlari = []

    elif PROFIL["seviyeler"] and seviye_bul(metin) is not None:
        sira = seviye_bul(metin)
        _, alan = PROFIL["seviyeler"][sira]
        seviye[alan], seviye_adi[alan] = metin, ""
        # DAHA DAR SEVIYELER TEMIZLENIR: yeni bir KISIM, onceki BOLUM ve
        # AYIRIM'i gecersiz kilar. Temizlenmezse bir sonraki kismin ilk
        # maddeleri onceki kismin bolum adini tasir -- sessiz, yanlis veri.
        for _, dar in PROFIL["seviyeler"][sira + 1:]:
            seviye[dar] = seviye_adi[dar] = ""
        bekleyen_ad = alan
        baslik_satirlari = []

    elif (PROFIL["seviyeler"] and font == PROFIL["bolum_adi_fontu"]
          and bekleyen_ad is not None):
        # Bolum adi. Is Kanunu'nda bu font madde basligiyla AYNI (kalin);
        # ayirt eden sey bekleyen_ad -- yani hemen once bir "... BOLUM"
        # satiri gormus olmamiz. Bu daldan sonra bekleyen_ad None olur,
        # sonraki kalin satirlar madde basligi sayilir.
        seviye_adi[bekleyen_ad] = metin
        bekleyen_ad = None

    elif font == PROFIL["baslik_fontu"] and PROFIL["baslik_numarali"]:
        # ANAYASA YOLU: numaralandirmayla basliyorsa YENI baslik;
        # degilse yalnizca zaten baslik biriktiriyorsak DEVAM satiri.
        if BASLIK_BASI_DESENI.match(metin) or baslik_satirlari:
            baslik_satirlari.append(metin)
        else:
            # Govde metni ASLA italik degil. Basliga uymayan italik satir
            # dipnot gurultusudur -> govdeye koymuyoruz, tamamen atiyoruz.
            reddedilen_baslik += 1

    elif (font == PROFIL["baslik_fontu"] and acik_madde is not None
          and parantez_acik(" ".join(acik_madde["govde"]))):
        # DEVAM SATIRI -- baslik degil.
        # Acik parantez varken gelen kalin satir, maddenin metninin devamidir.
        acik_madde["govde"].append(metin)

    elif font == PROFIL["baslik_fontu"] and metin.startswith("("):
        # KANUN YOLU: baslik fontu KALIN ve kalin ayni zamanda fikra
        # isaretlerinde kullaniliyor: "(Ek fıkra:13/10/2022-7418/1 md.) ..."
        # Bunlar baslik degil, GOVDE. Parantezle basliyorlarsa govdeye gider.
        if acik_madde is not None:
            acik_madde["govde"].append(metin)

    elif font == PROFIL["baslik_fontu"]:
        # KANUN YOLU: basliklar tek satir ve duz kelime ("Amaç ve kapsam").
        # Biriktirmiyoruz, DEGISTIRIYORUZ -- cunku kanunun basindaki kunye
        # blogu da kalin ("Kanun Numarası", ": 5187", "Cilt : 43"). Biriktirsek
        # Madde 1'in basligi kunyenin tamami olurdu. Son kalin satir kazanir;
        # madde satirindan hemen once gelen o oldugu icin dogrusu da o.
        baslik_satirlari = [metin]

    elif acik_madde is not None:
        acik_madde["govde"].append(metin)

if acik_madde is not None:
    acik_madde["metin"] = " ".join(acik_madde.pop("govde"))
    maddeler.append(acik_madde)

print(f"Baslik olmaktan reddedilen satir : {reddedilen_baslik}")

# --- 4) Metadata'yi zenginlestir -------------------------------------
for madde in maddeler:
    # Baslikta degisiklik notu olabilir:
    #   "Teslim ve muhafaza yükümlülüğü (Değişik başlık:13/10/2022-7418/6 md.)"
    # Not, basligin PARCASI degil, bilgi. Ve baslik embed_metni'ne girdigi
    # icin "13/10/2022-7418/6" gibi tarih/sayilar embedding'e karisiyor.
    # Notu ayikliyoruz, degisiklik_notlari'na katiyoruz.
    # (Anayasa'da boyle baslik YOK -- olculdu, 0/198 -- yani bu degisiklik
    #  Anayasa ciktisini etkilemiyor, embedding'leri yeniden hesaplamak
    #  gerekmiyor. Basin Kanunu'nda 2 baslik etkileniyor.)
    baslik_notlari = NOT_DESENI.findall(madde["madde_basligi"])
    if baslik_notlari:
        madde["madde_basligi"] = NOT_DESENI.sub("", madde["madde_basligi"]).strip()

    # "Anayasa Madde 17" / "Basın Kanunu Ek Madde 1"
    # Belge adi SART: iki belge varken "Madde 17" belirsiz. Bu etiket
    # embed_metni'ne de girdigi icin anlam aramasi da belgeleri ayirt eder.
    madde["kaynak"] = belgeler.kaynak_etiketi(
        BELGE["kisa_ad"], madde["tur"], madde["madde_no"])
    madde["belge_turu"] = BELGE["belge_turu"]
    madde["belge_no"] = BELGE["belge_no"]
    madde["belge_adi"] = BELGE["belge_adi"]
    madde["degisiklik_notlari"] = baslik_notlari + NOT_DESENI.findall(madde["metin"])
    madde["mulga"] = madde["metin"].startswith("(Mülga")

    # Hiyerarsi parcalarini birlestir. DIKKAT: ayirici ancak dolu bir parca
    # varsa eklenir. Basin Kanunu'nda KISIM/BOLUM yok, yani "ust" bos --
    # sabit " > " yazilsa embed_metni " > Basın Kanunu Madde 1 ..." diye
    # baslardi ve o iki karakter 44 maddenin HER vektorune girerdi.
    # Anlami olmayan her karakter gurultudur.
    parcalar = [madde[f"{a}_adi"] for a in belgeler.HIYERARSI_ALANLARI
                if madde[f"{a}_adi"]]
    parcalar.append(f"{madde['kaynak']} — {madde['madde_basligi']}".strip(" —"))
    madde["embed_metni"] = " > ".join(parcalar) + f"\n\n{madde['metin']}"

# --- 5) Yaz -----------------------------------------------------------
with open(CIKTI_YOLU, "w", encoding="utf-8") as dosya:
    for madde in maddeler:
        dosya.write(json.dumps(madde, ensure_ascii=False) + "\n")

# --- 6) Kendi kendini kontrol ----------------------------------------
normal = [m["madde_no"] for m in maddeler if m["tur"] == "madde"]
gecici = [m["madde_no"] for m in maddeler if m["tur"] == "gecici"]
ekler = [m["madde_no"] for m in maddeler if m["tur"] == "ek"]
basliksiz = [m for m in maddeler if not m["madde_basligi"]]
uzunluklar = sorted(len(m["metin"]) for m in maddeler)

B = BELGE["beklenen"]


def bek(ad):
    """Beklenen deger varsa parantez icinde gosterir, yoksa hicbir sey demez.

    Bilmedigimiz bir sayi icin "beklenen" yazmak, olmayan bir bilgiyi
    varmis gibi gostermek olur.
    """
    return f"   (beklenen {B[ad]})" if ad in B else ""


print()
print(f"Toplam madde         : {len(maddeler):>6}{bek('toplam')}")
ucul = (f"   (beklenen {B['normal']} / {B.get('ek', 0)} / {B['gecici']})"
        if "normal" in B else "")
print(f"Normal / ek / gecici : {len(normal)} / {len(ekler)} / {len(gecici)}{ucul}")
if normal:
    print(f"Eksik normal numara  : {sorted(set(range(1, max(normal) + 1)) - set(normal)) or 'yok'}")
if ekler:
    print(f"Eksik ek numara      : {sorted(set(range(1, max(ekler) + 1)) - set(ekler)) or 'yok'}")
if gecici:
    print(f"Eksik gecici numara  : {sorted(set(range(1, max(gecici) + 1)) - set(gecici)) or 'yok'}")
print(f"Basliksiz madde      : {len(basliksiz):>6}")
print(f"  -> turleri         : {sorted(set(m['tur'] for m in basliksiz)) or 'yok'}")
print(f"Mulga madde          : {sum(m['mulga'] for m in maddeler):>6}{bek('mulga')}")
print(f"En uzun baslik       : {max(len(m['madde_basligi']) for m in maddeler)} karakter")
print(f"Metin uzunlugu       : en kisa {uzunluklar[0]}, medyan {uzunluklar[len(uzunluklar)//2]}, en uzun {uzunluklar[-1]}")
print(f"Yazildi              : {CIKTI_YOLU}")
