# PUANLAMA -- cevap metnini puanlayan saf parcalar
#
# Bu dosya hicbir sey CALISTIRMAZ ve dis dunyaya dokunmaz: internet yok,
# API yok, dosya okuma yok. Sadece "eline verilen metinde ne var" sorusuna
# cevap veren desenler ve fonksiyonlar. Bu yuzden bedava ve tekrarlanabilir.
#
# Kullananlar:
#   eval/cevap_puani.py     -- uretir + puanlar (API cagirir, pahali)
#   eval/yeniden_puanla.py  -- kayitli cevaplari puanlar (API yok, bedava)

import hashlib
import json
import re
import sys

sys.path.insert(0, "src")   # atif.py orada; yollar proje kokune goredir
import atif                 # noqa: E402  -- hukuk metnindeki atiflari cikarir
import belgeler             # noqa: E402  -- kimlik ve cozumleme kurallari
                            # (0.05 sn. arama.py olsa 3.9 sn surerdi -- olculdu)

# BILMIYORUM / MULGA_UYARISI: cevabin ICERIGINE bakan desenler.
# Madde numarasi cikarma isi burada DEGIL -- src/atif.py'de (serbest metin
# lehcesi). Eskiden bu dosyada kendi kopyasi vardi; src/arama.py sorgu
# yonlendirmede ayni deseni kullanmaya baslayinca ucuncu kopya cikmasin diye
# ortak eve tasindi. Bilginin tek dogru kaynagi olsun.
BILMIYORUM = re.compile(r"hüküm bulamadım|bulunmamaktadır|yer almamaktadır", re.I)
MULGA_UYARISI = re.compile(r"mülga|yürürlükten kaldır|kaldırılmış", re.I)


def anilan_maddeler(metin):
    """Cevapta anilan maddeler: {(tur, numara), ...}

    Isin kendisi src/atif.py'de. Bu isim burada duruyor cunku "cevapta
    anilan maddeler" puanlamanin kavrami; atif.anilan() ise genel bir arac
    (sorgu icin de kullanilacak). Ayni fonksiyon, iki farkli isim, iki
    farkli okuma acisi.
    """
    return atif.anilan(metin)


def gold_parmak_izi(sorular):
    """Gold set'in kimligi: soru sayisi + icerigin ozeti.

    NEDEN VAR: iki olcum sonucunu karsilastirmak, gold set'in AYNI oldugunu
    bilmeden gecersizdir. Bu proje bunu yasadi: 7 soru eklenince MRR
    0.902'den 0.876'ya "dustu" -- sistem kotulesmedi, kume degisti.
    Arama ayarlari provenansa yaziliyordu (bkz. arama.ayarlar()), gold set
    yazilmiyordu. Ayni hata, bir katman yukarida.

    OZET (hash) nedir: bir metni alip sabit uzunlukta bir parmak izi ureten
    islem. Tek harf degisse ozet tamamen degisir. Iki olcum dosyasinda ayni
    ozet varsa ayni sorular uzerinde olculdugu KESINDIR.

    Sorulari siralayarak ozetliyoruz: dosyadaki satir sirasi degisse bile
    ayni kume ayni ozeti vermeli. Onemli olan hangi sorular oldugu.
    """
    imza = json.dumps(
        sorted((k["soru"], list(k["beklenen"]), k["tur"]) for k in sorular),
        ensure_ascii=False)
    return {
        "soru_sayisi": len(sorular),
        "ozet": hashlib.sha256(imza.encode("utf-8")).hexdigest()[:12],
    }


def madde_metinleri(chunk_kayitlari):
    """chunk kayitlarindan {kimlik -> (metin, belge_no)} sozlugu kurar.

    Kimlik UCLU: (belge_no, tur, madde_no). Iki belge oldugundan beri
    (tur, no) yetmiyor.

    topla()'ya verilir. Saftir: diske gitmez, hazir listeyi cevirir.
    Boylece 03 bunu bellekteki motor["kayitlar"]dan, 04 diskten okudugu
    listeden kurar -- ayni dosyadan beslendikleri icin ayrisamazlar.
    """
    return {belgeler.kimlik(k): k["metin"] for k in chunk_kayitlari}


def _sira(kmlk):
    """None ile metin karsilastirilamaz. Kimligin ilk parcasi (belge_no)
    None olabiliyor -- "metin hangi belgeyi kastettigini soylememis" demek.
    Siralamada None'i bos metin sayiyoruz.
    """
    return (kmlk[0] or "", kmlk[1], kmlk[2])


def _etiket(kmlk):
    """('5187','ek',1) -> 'Basın Kanunu Ek Madde 1'"""
    belge_no, tur, no = kmlk
    kisa = next((b["kisa_ad"] for b in belgeler.BELGELER.values()
                 if b["belge_no"] == belge_no), belge_no)
    return belgeler.kaynak_etiketi(kisa, tur, no)


def topla(kayitlar, metinler=None):
    """Cevap kayitlarini sayar. 4 olcunun TEK hesaplandigi yer.

    Her kayit sunlari icerir: soru, tur, beklenen (sayi listesi),
    gonderilen ('tur:no' listesi), cevap (modelin yazdigi metin).

    metinler (istege bagli): {(tur,no) -> madde metni}. Verilirse 2. olcu
    IKIYE AYRILIR -- bkz. asagidaki not. Verilmezse eski davranis surer.

    Bu fonksiyon saftir: cevaplarin NASIL uretildigini bilmez. Ayni
    kayitlari verirsen ayni sayilari dondurur -- 03 de 04 de bunu cagirir,
    o yuzden ikisinin ayni sonucu vermesi bir tesadüf degil, zorunluluk.
    """
    s = {
        "toplam": len(kayitlar),
        "dogru_atif": 0,
        "olculebilir": 0,          # aramanin dogru maddeyi getirdigi sorular
        "dogrulanamayan_sayisi": 0,
        "dogrulanamayan_ornekleri": [],
        "ayirim_yapildi": metinler is not None,
        "aktarilmis_sayisi": 0,
        "aktarilmis_ornekleri": [],
        "kaynaksiz_sayisi": 0,
        "kaynaksiz_ornekleri": [],
        "bilmiyorum_dogru": 0,
        "bilmiyorum_toplam": 0,
        "belirsiz_sayisi": 0,
        "belirsiz_ornekleri": [],
        "mulga_uyardi": 0,
        "mulga_toplam": 0,
        "kayiplar": [],
    }

    for kayit in kayitlar:
        cevap = kayit["cevap"]
        gonderilen = {belgeler.metinden_kimlik(m) for m in kayit["gonderilen"]}
        beklenen = {belgeler.metinden_kimlik(m) for m in kayit["beklenen"]}

        # Cevapta anilan referanslar UCLU ve belge_no None olabilir ("Madde 19").
        # Her birini gonderilen kaynaklarla cozumluyoruz: dogru / belirsiz / yok.
        cozumlu = set()          # kaynakla eslesen kimlikler
        dogrulanamayanlar = set()
        for a in anilan_maddeler(cevap):
            durum, eslesenler = belgeler.cozumle(a, gonderilen)
            if durum == "yok":
                # Belge adi yoksa etiketi belge_no'suz gosteremiyoruz;
                # bilinen bir belge varsayamayiz, oldugu gibi kaydediyoruz.
                dogrulanamayanlar.add(a)
            else:
                cozumlu |= set(eslesenler)
                if durum in ("belirsiz", "tek_eslesme"):
                    # 5) YENI OLCU: model madde numarasini yazmis ama hangi
                    # BELGE oldugunu yazmamis. Tek belge varken bu sorun yoktu.
                    # Tek eslesme bulunsa bile buraya girer: o bir TAHMIN.
                    # Yasandi -- "Anayasa'nin 1, 2 ve 3. maddeleri" yazilmis,
                    # belge adi kacirilmis, kaynaklardaki Basin Kanunu Madde 1
                    # "dogru" diye onaylanmisti. Kendinden emin yanlis.
                    s["belirsiz_sayisi"] += 1
                    if len(s["belirsiz_ornekleri"]) < 4:
                        s["belirsiz_ornekleri"].append(
                            (kayit["soru"][:36], [_etiket(k) for k in eslesenler]))
        anilan = cozumlu
        if dogrulanamayanlar:
            s["dogrulanamayan_sayisi"] += 1
            if len(s["dogrulanamayan_ornekleri"]) < 4:
                s["dogrulanamayan_ornekleri"].append(
                    (kayit["soru"][:36],
                     [_etiket(a) if a[0] else f"? {a[1]} {a[2]}"
                      for a in sorted(dogrulanamayanlar, key=_sira)]))
            if metinler is not None:
                _ayir(s, kayit, gonderilen, dogrulanamayanlar, metinler)

        # 3) "Bilmiyorum" durustlugu -- beklenen bossa dogru davranis budur
        if not beklenen:
            s["bilmiyorum_toplam"] += 1
            if BILMIYORUM.search(cevap):
                s["bilmiyorum_dogru"] += 1
            continue

        # 1) Dogru atif -- SADECE arama dogru maddeyi getirdiyse olculur.
        # Getirmediyse modele hakaret olur: elinde olmayani anamaz.
        if beklenen & gonderilen:
            s["olculebilir"] += 1
            if anilan & beklenen:
                s["dogru_atif"] += 1
            else:
                s["kayiplar"].append(
                    (kayit["tur"], kayit["soru"][:38],
                     [_etiket(k) for k in sorted(beklenen, key=_sira)],
                     [_etiket(k) for k in sorted(anilan, key=_sira)]))

        # 4) Mulga uyarisi
        if kayit["tur"] == "mulga":
            s["mulga_toplam"] += 1
            if MULGA_UYARISI.search(cevap):
                s["mulga_uyardi"] += 1

    return s


def _ayir(s, kayit, gonderilen, dogrulanamayanlar, metinler):
    """Dogrulanamayan atiflari iki sinifa boler.

    NEDEN: "dogrulanamayan atif" iki cok farkli seyi tek kutuda topluyordu.
      a) AKTARILMIS -- numara, gonderilen bir kaynagin METNINDE atif olarak
         geciyor. Model dogru davrandi: eline verilen metindeki gondermeyi
         aktardi. Hukuk metinleri birbirine atif yapar, bu kacinilmaz.
         Ornek: Madde 27 gonderildi; metni "1 inci, 2 nci ve 3 uncu maddeleri"
         diyor; model 1, 2, 3'u andi.
      b) KAYNAKSIZ -- numara hicbir gonderilen kaynagin metninde yok.
         ALARM: model ezberinden konusmus olabilir.

    Tek sayi olarak bakinca (b), (a)'nin icinde kayboluyordu. Gercek bir
    uydurma oldugunda sayi 1/40'tan 2/40'a cikacak ve "yine atif
    aktarmistir" diye gecilecekti.

    NOT: bir soru hem (a) hem (b) icerebilir; ikisinde de sayilir.
    ESKIDEN: "geciciler (a) olamaz -- atif deseni gecici/normal ayrimi yapmaz."
    Artik yapiyor: atif.hedefler() (tur, numara) cifti donduruyor, dolayisiyla
    gecici/ek maddeye yapilan atif da AKTARILMIS sayilabiliyor.
    """
    # Gonderilen kaynaklarin metinlerinde hangi maddelere atif var?
    # ATIF BELGE ICINDE: kaynagin belge_no'su hedefin de belge_no'su olur.
    # Basin Kanunu'nun "5 inci ve 6 nci maddeler"i o kanunun maddeleridir.
    atif_kaynagi = {}
    for g in gonderilen:
        for hedef_tur, hedef_no in atif.hedefler(metinler.get(g, "")):
            atif_kaynagi.setdefault((g[0], hedef_tur, hedef_no), set()).add(g)

    # dogrulanamayanlar UCLU ve belge_no None olabilir ("Madde 19" denmis).
    # Belge belirsizse hangi belgenin atfi oldugunu da bilemeyiz -> aktarilmis
    # sayilabilmesi icin en az bir belgede atif hedefi olmasi yeterli.
    def aktarilmis_mi(a):
        belge_no, tur, no = a
        if belge_no is not None:
            return (belge_no, tur, no) in atif_kaynagi
        return any(k[1] == tur and k[2] == no for k in atif_kaynagi)

    aktarilmis = {a for a in dogrulanamayanlar if aktarilmis_mi(a)}
    kaynaksiz = dogrulanamayanlar - aktarilmis

    if aktarilmis:
        s["aktarilmis_sayisi"] += 1
        if len(s["aktarilmis_ornekleri"]) < 4:
            nereden = sorted({_etiket(kaynak)
                              for a in aktarilmis
                              for hedef, kaynaklar in atif_kaynagi.items()
                              if hedef[1] == a[1] and hedef[2] == a[2]
                              and (a[0] is None or hedef[0] == a[0])
                              for kaynak in kaynaklar})
            s["aktarilmis_ornekleri"].append(
                (kayit["soru"][:36], sorted(a[2] for a in aktarilmis), nereden))
    if kaynaksiz:
        s["kaynaksiz_sayisi"] += 1
        if len(s["kaynaksiz_ornekleri"]) < 4:
            s["kaynaksiz_ornekleri"].append(
                (kayit["soru"][:36],
                 [_etiket(a) if a[0] else f"? {a[1]} {a[2]}"
                  for a in sorted(kaynaksiz, key=_sira)]))


def rapor(s):
    """topla()'nin sonucunu ekrana basar. Metinler TEK yerde dursun."""
    print(f"  1) Dogru atif    : {s['dogru_atif']}/{s['olculebilir']}"
          f"  %{100 * s['dogru_atif'] / max(s['olculebilir'], 1):.0f}"
          f"   (arama dogru maddeyi getirdiginde model onu andi mi)")
    print(f"  2) Dogrulanamayan atif: {s['dogrulanamayan_sayisi']}/{s['toplam']} soruda var"
          f"   (kaynaklarda olmayan madde numarasi anilmis)")
    if s["ayirim_yapildi"]:
        print(f"     a) aktarilmis : {s['aktarilmis_sayisi']}/{s['toplam']}"
              f"   NORMAL -- numara, gonderilen bir kaynagin metninde atif olarak geciyor")
        for soru, numaralar, nereden in s["aktarilmis_ornekleri"]:
            print(f"          - {soru:<38} {numaralar}  <- {', '.join(nereden)}")
        print(f"     b) kaynaksiz  : {s['kaynaksiz_sayisi']}/{s['toplam']}"
              f"   ALARM -- hicbir kaynakta yok, model ezberinden yazmis olabilir")
        for soru, numaralar in s["kaynaksiz_ornekleri"]:
            print(f"          - {soru:<38} {numaralar}")
    else:
        for soru, uydurma in s["dogrulanamayan_ornekleri"]:
            print(f"       - {soru:<38} anilan ama gonderilmemis: {uydurma}")
        print("       (ayirim yapilamadi: madde metinleri verilmedi)")
    print(f"  3) 'Bilmiyorum'  : {s['bilmiyorum_dogru']}/{s['bilmiyorum_toplam']}"
          f"   (cevabi olmayan soruda durust davrandi mi)")
    print(f"  4) Mulga uyarisi : {s['mulga_uyardi']}/{s['mulga_toplam']}"
          f"   (kaldirilmis maddede uyardi mi)")
    # 5) IKI BELGEDEN BERI YENI: numarayi yazmis ama BELGEYI yazmamis.
    # Tek belge varken bu sorun yoktu. "Madde 19" iki kanunda da var.
    print(f"  5) Belge adi yok : {s['belirsiz_sayisi']}/{s['toplam']} soruda"
          f"   (madde numarasi anilmis ama hangi belge oldugu yazilmamis)")
    for soru, adaylar in s["belirsiz_ornekleri"]:
        print(f"       - {soru:<38} hangisi? {adaylar}")

    if s["kayiplar"]:
        print("\n  DOGRU MADDE ELDEYDI AMA MODEL ANMADI:")
        for tur, soru, beklenen, anilan in s["kayiplar"]:
            print(f"    [{tur}] {soru}")
            print(f"        beklenen {beklenen}  |  cevapta anilan {anilan}")


def fark_satiri(etiket, a, b, bicim="{:.2f}", tersi_iyi=False, genislik=34):
    """A/B karsilastirma tablosunda tek satir: eski deger, yeni deger, fark.

    tersi_iyi=True -> kucuk olmasi iyi olan olculer (maliyet, hata sayisi).

    UCUN KURALI: bu fonksiyon eval/05 ve eval/06'da ayri ayri duruyordu.
    Iki ornekte bilerek birlestirilmedi -- iki ornek, "gercekten ortak" ile
    "tesadufen benzer"i ayirt etmeye yetmez. Ucuncu ornek (eval/07) gelince
    kalibin gercekten ortak oldugu goruldu ve buraya alindi.

    DIKKAT: "IYI"/"KOTU" damgasi sadece farkin YONUNU soyler. Deger mi
    sorusuna sayinin BUYUKLUGUNE bakmadan cevap verilemez -- ornek: baglam
    ortalamasi 5,80'den 6,00'a cikmisti ("KOTU"), mutlak olarak bu butun
    gold set boyunca 1 fazla kaynak demekti.
    """
    fark = b - a
    if abs(fark) < 1e-9:
        isaret = "="
    else:
        iyi = (fark < 0) if tersi_iyi else (fark > 0)
        isaret = "IYI" if iyi else "KOTU"
    print(f"{etiket:<{genislik}}{bicim.format(a):>10}{bicim.format(b):>10}"
          f"   {fark:+.2f}  {isaret}")
