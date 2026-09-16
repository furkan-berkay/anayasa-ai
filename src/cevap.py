# CEVAP KATMANI -- ortak sistem talimati, kaynak bicimleme ve LLM cagrisi
#
# NEDEN AYRI DOSYA: src/arama.py ile birebir ayni gerekce. Arama tarafinda
# "olctugumuz sey ile kullandigimiz sey ayrismasin" diye tek kaynak yapilmisti;
# cevap tarafinda yapilmamisti ve UC KUSUR dogurdu (12 Eylul'de bulundu):
#
#   1) SISTEM TALIMATI IKI KOPYAYDI VE AYRILMISTI.
#      src/12 : "6. Turkce, kisa ve net ol. Yorum katma; metinde ne yaziyorsa
#                onu aktar."
#      eval/03: "6. Turkce, kisa ve net ol."
#      Yani butun cevap kalitesi sayilari (dogru atif 34/34, bilmiyorum 5/5,
#      mulga 5/5) kullanicinin aldigi sistemden FARKLI bir talimatla olculmustu.
#
#   2) KAYNAK ETIKETI IKI KOPYAYDI VE AYRILMISTI.
#      src/12, atifla eklenen maddelerde sebebini yaziyordu
#      ("... bu maddeye ATIF YAPTIGI ICIN eklendi"); eval/03 yazmiyordu.
#      Model, olcumde urunde gordugu bilgiyi gormuyordu.
#
#   3) eval/03 IKILI KIMLIK YAZIYORDU -- (tur, no), belge_no yok. Kimlik
#      ucluye ciktiginda guncellenmemis. Betik bugun calissa 69 sorunun
#      tamamini sorduktan SONRA cokerdi (puanlama 3 parca bekliyor).
#
# ILKE: bir katmanin "dogru davranisi" tek bir yerde tanimlanmali. Iki kopya
# gurultuyle degil SESSIZCE ayrilir; hata mesaji vermez, sadece iki dosya
# farkli seyler soylemeye baslar.
#
# HAFIF DEGIL: openai ve dotenv import eder. Sadece cevap uretecek olan
# cagirir; arama veya puanlama yapan betikler bunu import etmemeli.

import hashlib
import inspect
import os

import belgeler   # belge defteri: talimat, kapsamini oradan ogrenir

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# TALIMAT DEFTERDEN URETILIYOR, ELLE YAZILMIYOR.
# Sebep 16 Eylul'de test ederken goruldu: sistem uc belgeyle calisiyordu ama
# talimat hala "Sen Anayasa asistanisin" diyordu ve modele Is Kanunu maddeleri
# veriliyordu. "Kedi beslemek hangi maddede?" sorusuna gelen sekiz kaynagin
# hicbiri Anayasa degilken cevap "Anayasa metninde bulamadim" oldu.
# Veri uc belgeye cikti, kimlik ucluye cikti, olcum uc belgeye cikti -- ama
# metin sabiti tek belgede kaldi. Hicbir test, hicbir olcu bunu goremedi;
# bir metin sabiti derleyiciye gorunmez.
# Dorduncu belge eklenince bu cumle kendiliginde guncellenir.
_BELGE_ADLARI = ", ".join(b["belge_adi"] for b in belgeler.BELGELER.values())

SISTEM_TALIMATI = f"""Sen Türk mevzuatı üzerinde çalışan bir araştırma asistanısın.

Elindeki belgeler: {_BELGE_ADLARI}.

KURALLAR:
1. SADECE aşağıda verilen madde metinlerini kullan. Kendi bilgini KULLANMA.
2. Verilen metinlerde cevap yoksa aynen şunu yaz:
   "Verilen metinlerde bu konuda hüküm bulamadım."
3. Her iddian için kaynağını BELGE ADIYLA belirt: "Anayasa Madde 28",
   "Basın Kanunu Madde 3", "Basın Kanunu Ek Madde 1" gibi. Sadece
   "Madde 3" YAZMA — birden fazla belge var, hangisi olduğu belirsiz kalır.
4. Madde metninden alıntı yapacaksan tırnak içinde ver.
5. Bir maddenin tüm metni "(Mülga: ...)" ibaresinden ibaretse, o maddenin
   BU KONUYU DÜZENLEDİĞİNİ ama belirtilen tarihte yürürlükten kaldırıldığını
   söyle. "Hüküm bulamadım" DEME; hangi maddede olduğunu ve kaldırıldığını yaz.
6. Türkçe, kısa ve net ol. Yorum katma; metinde ne yazıyorsa onu aktar."""


def talimat_izi():
    """Sistem talimatinin parmak izi.

    NEDEN VAR: gold set'in izi gibi (puanlama.gold_parmak_izi). Bir olcum
    kaydi "hangi model" bilgisini tasiyordu ama "hangi talimat" bilgisini
    tasimiyordu. Talimat degisince eski sayilar karsilastirilamaz hale gelir
    ve bunu anlamanin hicbir yolu kalmaz.
    """
    return hashlib.md5(SISTEM_TALIMATI.encode("utf-8")).hexdigest()[:12]


def kaynak_bicimi_izi():
    """kullanici_mesaji() fonksiyonunun KAYNAK KODUNUN parmak izi.

    NEDEN FONKSIYONUN KODU: modele giden metni belirleyen iki sey var --
    sistem talimati ve kaynaklarin bicimi. Ikincisi bir metin sabiti degil,
    bir fonksiyon; parmak izini almanin tek dogru yolu kodunu ozetlemek.

    12 Eylul'de tam bu gerekti: kaynak etiketine "... bu maddeye ATIF YAPTIGI
    ICIN eklendi" bilgisi eklendi. Talimat degismedigi icin talimat_izi ayni
    kaldi, ama MODELE GIDEN METIN degisti. Talimat izi tek basina bakilsaydi
    eski ve yeni olcumler "ayni sistem" gorunurdu. Gorunmemeli.

    (Ayni fikir Streamlit'in onbelleginde de var: bir fonksiyonun onbellek
    kimligi, o fonksiyonun kaynak kodundan uretilir.)
    """
    try:
        kod = inspect.getsource(kullanici_mesaji)
    except OSError:
        # Fonksiyon bir dosyada degilse (terminale yapistirilmis, ya da calisma
        # aninda uretilmis) kaynak kodu okunamaz. Provenans ATILMAZ: "bilmiyorum"
        # yazilir. Sessizce dogru bir iz uydurmak, izin kendisinden kotudur.
        return "kaynak-okunamadi"
    return hashlib.md5(kod.encode("utf-8")).hexdigest()[:12]


def ayarlar(**degisiklikler):
    """Cevap katmaninin provenansi: bu cevabi hangi sistem uretti?

    arama.ayarlar() ile ayni rolu oynar, cevap tarafi icin.

    DIKKAT -- CAGIRAN EZDIGI DEGERI BILDIRMEK ZORUNDA. Bu sozluk varsayilanlari
    yazar; sor() baska degerle cagrilirsa provenans YALAN SOYLER. Yasanmis
    ornek arama tarafinda: eval/03 yeniden siralamayi acik kosuyordu ama
    provenansa "kapali" yaziliyordu.

        cevap.ayarlar(hizli=True)     # sor(..., hizli=True) ile cagrildiysa

    Yaklasik dogru bir provenans, provenans degildir.
    """
    ayar = {
        "talimat_izi": talimat_izi(),
        "kaynak_bicimi_izi": kaynak_bicimi_izi(),
        "hizli": False,          # sor()'un varsayilani
    }
    ayar.update(degisiklikler)
    return ayar


def ayar_oku(ad):
    """.env dosyasindan bir ayari okur. Eksikse ne yapilmasi gerektigini soyler.

    Kodda yedek deger YOK: .env neyse odur. Sessizce yanlis adrese baglanmak,
    erken ve net durmaktan cok daha pahalidir.
    """
    deger = os.environ.get(ad, "").strip()
    if not deger:
        raise SystemExit(
            f"\n.env dosyasinda '{ad}' satiri yok ya da bos.\n"
            f"Muhtemel sebep: kullanmak istedigin blogun basindaki # isaretlerini\n"
            f"kaldirmayi unuttun. Dosyayi acip kontrol et."
        )
    return deger


def istemci(zaman_asimi=600.0):
    """LLM istemcisini .env'deki ayarlarla kurar.

    Kodda "lokal mi bulut mu" dali YOK. Ikisi de OpenAI-uyumlu API konusuyor;
    aradaki tek fark adres ve anahtar, ikisi de .env'den geliyor.
    Geriye (istemci, adres, model_adi) doner.
    """
    adres = ayar_oku("LLM_ADRES")
    anahtar = ayar_oku("LLM_ANAHTAR")
    model_adi = ayar_oku("LLM_MODEL")
    return OpenAI(base_url=adres, api_key=anahtar, timeout=zaman_asimi), adres, model_adi


def kullanici_mesaji(sonuclar, soru):
    """Bulunan maddeleri modele gonderilecek tek bir metne cevirir.

    Her kaynagin etiketinde UC bilgi olabilir:
      - kaynak adi         : "Anayasa Madde 28"
      - mulga isareti      : yururlukten kaldirilmissa
      - atif sebebi        : bu madde neden listede? (koltuk almadi, eklendi)

    Ucuncusu onemli: atifla eklenen bir madde soruyla dogrudan ilgili
    olmayabilir. Model bunu bilmezse onu da cevaba karistirmaya calisir.
    """
    bloklar = []
    for sira, sonuc in enumerate(sonuclar, start=1):
        kayit = sonuc["kayit"]
        etiket = f"Kaynak {sira} | {kayit['kaynak']}"
        if kayit["mulga"]:
            etiket += " | [MÜLGA]"
        if sonuc["nereden"].startswith("atif"):
            kim = sonuc["nereden"][5:-1]        # "atif(Anayasa Madde 28)" -> icindeki ad
            etiket += f" | {kim} bu maddeye ATIF YAPTIĞI İÇİN eklendi"
        etiket += f" | {kayit['madde_basligi'] or 'başlıksız'}"
        bloklar.append(f"[{etiket}]\n{kayit['metin']}")

    return ("--- İLGİLİ MEVZUAT MADDELERİ ---\n\n"
            + "\n\n".join(bloklar)
            + f"\n\n--- SORU ---\n{soru}")


def sor(llm, model_adi, mesaj, hizli=False):
    """Modeli cagirir. Geriye (yanit, kacinci_denemede, hatalar) doner.

    AYAR MERDIVENI: her model her ayari kabul etmiyor. Ornegin gpt-5.6-*
    temperature=0'i reddediyor ("Only the default (1)"), lokal GLM ise
    reasoning_effort'u anliyor. Idealden basite dogru deniyoruz:
      1) temperature=0 + ek ayarlar   (ayni soruya ayni cevap, dusunme kapali)
      2) temperature=0                (ek ayar reddedildiyse)
      3) hicbir ayar                  (temperature de reddedildiyse)

    Tekrar eden basamaklar ayiklanir -- yoksa ayni istek bosuna iki kez gider.
    yanit None donerse hicbiri calismadi; hatalar listesine bak.
    """
    ek = {"extra_body": {"reasoning_effort": "none"}} if hizli else {}
    adaylar = [dict(temperature=0, **ek), dict(temperature=0), dict()]

    denemeler = []
    for aday in adaylar:
        if aday not in denemeler:
            denemeler.append(aday)

    mesajlar = [
        {"role": "system", "content": SISTEM_TALIMATI},
        {"role": "user", "content": mesaj},
    ]

    hatalar = []
    for sira, deneme in enumerate(denemeler, start=1):
        try:
            return llm.chat.completions.create(
                model=model_adi, messages=mesajlar, **deneme), sira, hatalar
        except Exception as hata:
            hatalar.append((sira, hata))
    return None, None, hatalar
