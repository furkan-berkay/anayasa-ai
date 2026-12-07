# ORTAK ARAMA MOTORU
#
# Aramanin TEK dogru yeri burasi. Hem src/sor.py hem de
# eval/ altindaki olcum betikleri bu dosyayi kullanir.
# Boylece "olctugumuz sey" ile "kullandigimiz sey" ayni kalir.
#
# Yontem: MELEZ ARAMA
#   - Anlam aramasi (embedding): kavramlari bulur, tam ifadelerde koru
#   - Kelime aramasi (BM25)    : tam ifadeleri bulur, kavramlarda kor
#   - Ikisini KARISTIRMIYORUZ. Anlam aramasinin ilk 4'unu oldugu gibi
#     aliyoruz, 5. koltugu kelime aramasina ayiriyoruz.

import difflib
import json
import re

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

import atif       # atif deseni: src/atif.py -- hafif, eval/puanlama.py de kullanir
import belgeler   # belge defteri: hangi belgeler, hangi dosyalar, hangi kimlik

EMBED_MODELI = "BAAI/bge-m3"
RERANK_MODELI = "BAAI/bge-reranker-v2-m3"

ANLAM_KOLTUGU = 4       # 5 sonuctan kaci anlam aramasindan gelsin
TOPLAM_SONUC = 5
# EN_FAZLA_ATIF: bulunan maddelerin atif yaptigi en fazla kac madde eklensin.
#
# 3 -> 5 (7 Aralik 2026). Sinir dolunca madde dusuyordu ve model, kaynak
# metnini sadakatle aktarip dusen maddeyi aninca arayuzde "gonderilemedi,
# denetlenemedi" rozeti cikiyordu. Yani sinir, kullaniciya gorunen bir
# eksiklik uretiyordu.
#
# TARANDI (85 soru). Sinir 5'te DOYUYOR -- 6, 8 ve 12 birebir ayni sonucu
# veriyor, yani 5 bu korpusta "hicbir atif dusmuyor" noktasi:
#
#   sinir   isirdi   dusen madde   acik madde   baglam (karakter)
#       3   4 soru             8           87              4,505
#       4   3 soru             3           83              4,598
#       5        0             0           80              4,706   <-- secilen
#       6        0             0           80              4,706
#      12        0             0           80              4,706
#
# BEDEL +%4,5 baglam. Kiyas: koltuk sayisini 5'ten 7'ye cikarmak +%44
# baglam karsiligi 1 soru kazandiriyordu ve REDDEDILMISTI. Buradaki takas
# karsilastirilamayacak kadar iyi.
#
# 5 BU KORPUSUN SAYISI, evrensel degil: besinci bir belge gelirse en yogun
# atif yapan maddesi siniri yeniden zorlayabilir. O zaman arayuzdeki uyari
# bunu soyler (arama.DUSEN_ATIFLAR) -- sessizce kaybetmiyoruz.
EN_FAZLA_ATIF = 5
ATIF_KAYNAK_SAYISI = 3  # atiflari SADECE ilk kac sonuctan takip et (zayif sonuclardan degil)
SORGU_YONLENDIRME = True  # sorguda madde numarasi varsa o maddeyi dogrudan getir

# YENIDEN SIRALAMA (reranking) -- varsayilan KAPALI.
# Kazanci olculmeden acilmaz. Olcum: eval/ab_yeniden_siralama.py
#
# Ne yapar: anlam aramasi soruyu ve maddeyi AYRI AYRI vektore ceviriyor;
# madde vektoru hesaplanirken soru henuz yoktu. Uzun bir maddede (Madde 19)
# her sey tek vektore ortalaniyor, keskinlik kayboluyor. Yeniden siralama
# soruyu ve maddeyi BIRLIKTE okuyan bir modele az sayida adayi puanlatir.
#
# Neden 10 aday: hiz olculdu -- 5 aday 75 ms, 10 aday 297 ms, 20 aday 1611 ms.
# Simdiki arama toplam ~70 ms. Havuzu buyutmenin faydasi yok cunku dogru madde
# zaten %98 oranla ilk 5'te; is bulmak degil SIRALAMAK.
YENIDEN_SIRALAMA = False
ADAY_SAYISI = 10

# YAZIM DUZELTME -- varsayilan KAPALI, kazanci olculmeden acilmaz.
#
# NEDEN 7 ARALIK'TA GERI GELDI: Eylul'de "yapilmadi, bilincli karar" denmisti,
# gerekce "11 yazim hatali sorudan 10'u zaten calisiyor, hedef 1 soru"ydu.
# O gerekce curudu. Ayni soru, iki yazim:
#   "boanma davsinda velayet kime veirlir"   -> dogru madde HIC gelmiyor
#   "bosanma davasinda velayet kime verilir" -> 1. sirada
# Gold set'teki yazim hatali sorularin her birinde TEK hata var; gercek
# kullanici bir cumlede uc hata yapiyor. Kullanici bunu Eylul'de zaten
# soylemisti: "gold set'in sorularini biz yazdik".
#
# NEDEN KORPUS DAGARCIGI YETIYOR (Eylul'deki itirazin siniri):
# Eylul'de "korpustan uretilen sozlukle duzeltilemez" denmisti ve bu
# "gozalti" ornegi icin DOGRU -- o kelime Anayasa'da hic gecmiyor.
# Ama tersi de dogru: "boanma" dagarcikta yok, "bosanma" VAR. Yani dagarcik
# bedava bir sozluk; sadece kendi kelimelerini duzeltebiliyor. Sinirli ama
# bedavaya sinirli.
YAZIM_DUZELTME = True   # OLCULDU: bulunan 73 -> 76, 1. sira 60 -> 65
YAZIM_BENZERLIK = 0.80  # bu oranin altinda benzeyen kelimeye dokunma
YAZIM_EN_KISA = 5       # kisa kelimelerde "yakin" cok fazla sey olur
YAZIM_ONEK = 1          # ilk kac harf TUTMAK ZORUNDA -- asagida anlatiliyor

# ATIF SINIRININ DUSURDUGU MADDELER -- son ara() cagrisina ait.
#
# NEDEN VAR: sinir doldugunda asagida bir print() basiliyordu. Streamlit
# arayuzunde o print HICBIR YERE gitmiyor (olculdu: sunucu kutugunde dize
# hic gecmiyor). Sonuc: kullanici "Madde 74 kaynaklarda YOK" diye KIRMIZI
# bir rozet goruyor ve modelin uydurdugunu saniyor -- oysa maddeyi BIZ
# dusurduk. Modeli haksiz suclayan bir arayuz, olcum aletindeki dort hatanin
# aynisini yapiyor demektir (bkz. "uydurma atif" -> "dogrulanamayan atif").
#
# NEDEN DONUS DEGERI DEGIL: ara() ucuncu bir deger dondurseydi onu cagiran
# yedi dosyanin hepsi degisirdi. Cagiran kosudan SONRA buraya bakar.
#
# shortcut: tek kullanicilik -- iki arama ayni anda calisirsa listeler
# karisir; cok kullanicili bir arayuze gecilirse donus degerine tasinmali.
DUSEN_ATIFLAR = []

def yazimi_duzelt(soru, dagarcik):
    """Belgelerde HIC gecmeyen kelimeleri, dagarciktaki en yakin kelimeyle degistirir.

    Ikisi de sart:
      - kelime dagarcikta YOKSA dokunulur. Varsa zaten dogru yazilmistir;
        ona dokunmak calisan sorgulari bozar.
      - benzerlik esigin ustundeyse degistirilir. Altindaysa "bu kelimeyi
        tanimiyorum ama neye benzettigimden de emin degilim" demektir;
        tahmin etmek, bilmemekten kotudur.

    Noktalama ve buyuk harf KORUNUR: sadece eslesen kelimeler degisir.
    Sebep: ara() sorguyu yonlendirme icin de okuyor ("Madde 19 ne diyor?").
    Sorguyu kelimelerine ayirip yeniden kurmak o okumayi bozardi.
    """
    def kelimeyi_degistir(eslesme):
        kelime = eslesme.group(0)
        kucuk = kelime.lower()
        if kucuk.isdigit() or len(kucuk) < YAZIM_EN_KISA or kucuk in dagarcik:
            return kelime
        yakin = difflib.get_close_matches(kucuk, dagarcik, n=1,
                                          cutoff=YAZIM_BENZERLIK)
        # ONEK KURALI -- bu olmadan duzeltici zarar veriyordu.
        # Sadece benzerlik esigiyle calistirildiginda 85 sorunun 39'unu
        # degistirdi ve degisimlerin cogu sacmaydi:
        #   evime -> cevirme      nelerdir -> elverir     basin -> rasin
        # Sebep: hukuk metninde gecmeyen GUNLUK kelimeler de "tanimsiz"
        # sayiliyor ve bir hukuk terimine ceviriliyor.
        # Kural: yazim hatasi kelimenin BASINI nadiren bozar.
        #   boanma -> bosanma     nafka -> nafaka      sendka -> sendika
        # Yukaridaki uc zararli ornegin ucunde de ilk harf tutmuyor.
        # Olculdu (85 soru): onek kurali olmadan 4 kazanc / 2 zarar,
        # onek kurali ile 4 kazanc / 1 zarar ve 1. sira 63 -> 65.
        if not yakin or yakin[0][:YAZIM_ONEK] != kucuk[:YAZIM_ONEK]:
            return kelime
        return yakin[0]

    return re.sub(r"\w+", kelimeyi_degistir, soru)


def ayarlar(**degisiklikler):
    """Aramanin o anki ayarlarini sozluk olarak dondurur.

    NEDEN VAR: bir olcum dosyasi "model ne cevap verdi"yi saklar ama
    "hangi sistem sordu"yu saklamazsa, aylar sonra o dosya karsilastirilamaz
    hale gelir. Iki dosyanin sayilarini yan yana koymak ancak ayarlar
    ayniysa gecerlidir. Buna PROVENANS denir: sayinin dogum kaydi.
    Bu bir vaka uzerine eklendi -- iki eski kayit dosyasindan biri atif
    takibi eklenmeden once uretilmisti ve fark modele mal edilmisti.

    DIKKAT idi, ARTIK DEGIL: ara() bu sabitleri VARSAYILAN olarak kullanir.
    Cagiran elle baska deger verirse bu sozluk yalan soyluyordu. Ornek:
    eval/03 yeniden siralamayi acik calistirdiginda provenansa "kapali"
    yaziliyordu -- yani kayit, kendisini ureten sistemi yanlis tanitiyordu.
    Cozum: cagiran ezdigi degeri buraya da bildirir.

        arama.ayarlar(yeniden_siralama=True, rerank_modeli=arama.RERANK_MODELI)

    Provenansin butun amaci "bu sayiyi hangi sistem uretti" sorusuna dogru
    cevap vermek; yaklasik dogru bir provenans, provenans degildir.
    """
    ayar = {
        "belgeler": [b["belge_no"] for b in belgeler.BELGELER.values()],
        "embed_modeli": EMBED_MODELI,
        "toplam_sonuc": TOPLAM_SONUC,
        "anlam_koltugu": ANLAM_KOLTUGU,
        "en_fazla_atif": EN_FAZLA_ATIF,
        "atif_kaynak_sayisi": ATIF_KAYNAK_SAYISI,
        "sorgu_yonlendirme": SORGU_YONLENDIRME,
        "yazim_duzeltme": YAZIM_DUZELTME,
        "yazim_benzerlik": YAZIM_BENZERLIK if YAZIM_DUZELTME else None,
        "yeniden_siralama": YENIDEN_SIRALAMA,
        "aday_sayisi": ADAY_SAYISI,
        "rerank_modeli": RERANK_MODELI if YENIDEN_SIRALAMA else None,
    }
    ayar.update(degisiklikler)
    return ayar


def kelimele(metin):
    """Metni kelimelere boler ve kucuk harfe cevirir.

    \\w+  ->  harf/rakam dizileri. Noktalama ve bosluklar atilir.
    'Basın hürdür, sansür edilemez.' -> ['basın','hürdür','sansür','edilemez']
    """
    return re.findall(r"\w+", metin.lower())


def yukle(reranker=False):
    """Maddeleri, vektorleri, kelime indeksini ve modeli bir kez yukler.

    Sonuc bir sozluk: icinde aramanin ihtiyac duydugu her sey var.
    Bir kez cagirilir, sonra ara() defalarca kullanilir.

    reranker=True -> yeniden siralama modelini de yukler. Varsayilan False
    cunku o model 2.1 GB ve yuklenmesi 5.3 sn suruyor (olculdu); ihtiyaci
    olmayan betikler bu bedeli odememeli.
    """
    # BUTUN BELGELERI SIRAYLA YUKLE.
    # Chunk'lar ve vektorler AYNI dongude okunuyor -- kayit i, vektor satiri i
    # olmak zorunda. Ayri dongulerde okunsa siralarin ayni kalmasi bir umuda
    # baglanirdi; boyle yapisal olarak garanti.
    kayitlar = []
    vektor_parcalari = []
    for anahtar, belge in belgeler.BELGELER.items():
        with open(belge["chunk"], encoding="utf-8") as dosya:
            bu_kayitlar = [json.loads(satir) for satir in dosya if satir.strip()]
        bu_vektorler = np.load(belge["vektor"])
        if len(bu_kayitlar) != bu_vektorler.shape[0]:
            raise SystemExit(
                f"HATA ({anahtar}): {len(bu_kayitlar)} chunk ama "
                f"{bu_vektorler.shape[0]} vektor var.\n"
                f"uv run python src/chunks.py {anahtar} && "
                f"uv run python src/embed.py {anahtar}"
            )
        kayitlar.extend(bu_kayitlar)
        vektor_parcalari.append(bu_vektorler)
    vektorler = np.vstack(vektor_parcalari)

    # Kelime aramasi icin: her maddenin kelime listesi.
    # BM25 hangi kelimenin kac maddede gectigini kendisi sayar.
    madde_kelimeleri = [kelimele(k["embed_metni"]) for k in kayitlar]
    bm25 = BM25Okapi(madde_kelimeleri)

    return {
        "kayitlar": kayitlar,
        # Belge filtresi icin: kayit i hangi belgeye ait. Bir kez kuruluyor,
        # her sorguda 1410 kayit uzerinde dongu donmemek icin.
        "belge_nolari": np.array([k["belge_no"] for k in kayitlar]),
        # Yazim duzeltmenin sozlugu. BM25'in gordugu kelimelerin AYNISI --
        # iki ayri dagarcik olsaydi sessizce ayrilirlardi.
        "kelime_dagarcigi": {k for liste in madde_kelimeleri for k in liste},
        "atif_haritasi": atif.harita_kur(kayitlar),
        # KIMLIK -> satir numarasi. Kimlik UCLU: (belge_no, tur, madde_no).
        # Onceden iki sozluk vardi (madde_no ile ve (tur,no) ile anahtarlanan);
        # iki belge olunca ikisi de CARPISIR: ("madde",19) hangi kanunun 19'u?
        "kimlik_indeksi": {belgeler.kimlik(k): i for i, k in enumerate(kayitlar)},
        "vektorler": vektorler,
        "bm25": bm25,
        "model": SentenceTransformer(EMBED_MODELI, device="mps"),
        "reranker": CrossEncoder(RERANK_MODELI, device="mps") if reranker else None,
    }


def ara(motor, soru, toplam=TOPLAM_SONUC, anlam_koltugu=ANLAM_KOLTUGU,
        en_fazla_atif=EN_FAZLA_ATIF, atif_kaynak_sayisi=ATIF_KAYNAK_SAYISI,
        yonlendir=SORGU_YONLENDIRME,
        yeniden_sirala=YENIDEN_SIRALAMA, aday_sayisi=ADAY_SAYISI,
        yazim_duzelt=YAZIM_DUZELTME, belge=None):
    """Soruya en uygun maddeleri bulur.

    Geriye bir liste dondurur; her eleman su alanlari tasir:
        kayit         -> maddenin kendisi (metin, numara, baslik, mulga...)
        anlam_skoru   -> embedding benzerligi (0-1 arasi)
        kelime_skoru  -> BM25 puani (0 = hic kelime eslesmedi)
        nereden       -> bu koltuga ne oturttu: "yonlendirme" | "anlam"
                         | "kelime" | "atif(Madde N)"
        rerank_skoru  -> yeniden siralama puani (kapaliysa None)
    """
    kayitlar = motor["kayitlar"]
    DUSEN_ATIFLAR.clear()   # bu kosuya ait; onceki kosununki sizmasin

    # Yazim duzeltme EN BASTA: duzeltilmis sorgu hem anlam aramasina, hem
    # kelime aramasina, hem yonlendirmeye gitsin. Tek yerde duzeltilirse
    # ucu farkli sorular gormus olurdu.
    if yazim_duzelt:
        soru = yazimi_duzelt(soru, motor["kelime_dagarcigi"])

    # --- 0) BELGE FILTRESI ------------------------------------------
    # "Sadece Medeni Kanun'da ara" demenin karsiligi.
    #
    # NEDEN SKORLARI MASKELIYORUZ, SONUCU DEGIL: asagida aday listesi ilk
    # 20'ye kesiliyor. Eleme sonradan yapilsaydi, kucuk bir belge secildiginde
    # (Basin Kanunu 44 madde) o belgeden HICBIR madde ilk 20'ye giremeyebilir
    # ve filtre bos sonuc uretirdi. Maskeleme kesmeden once olmali.
    #
    # Anlam skoru -inf: argsort onlari en sona atar.
    # Kelime skoru 0  : "hicbir kelime eslesmedi" demek, ve kodun baska
    #   yerinde zaten "puan 0 ise koltuk verme" kurali var -- ayni dili
    #   konusuyoruz, yeni bir ozel durum uretmiyoruz.
    # DIKKAT: adi "belge_no" OLAMAZ -- asagidaki yonlendirme dongusu o adi
    # dongu degiskeni olarak kullaniyor ve bu degeri golgeliyor. Projede
    # ayni sinif hata iki kez yasandi (bkz. testler/olcum_testi.py).
    secili_belge_no = belgeler.BELGELER[belge]["belge_no"] if belge else None

    # --- 1) Anlam aramasi -------------------------------------------
    soru_vektoru = motor["model"].encode(soru, normalize_embeddings=True)
    anlam_skoru = motor["vektorler"] @ soru_vektoru

    # --- 2) Kelime aramasi ------------------------------------------
    kelime_skoru = motor["bm25"].get_scores(kelimele(soru))

    if secili_belge_no is not None:
        disarida = motor["belge_nolari"] != secili_belge_no
        anlam_skoru = np.where(disarida, -np.inf, anlam_skoru)
        kelime_skoru = np.where(disarida, 0.0, kelime_skoru)

    anlam_sirasi = list(np.argsort(anlam_skoru)[::-1][:20])
    kelime_sirasi = list(np.argsort(kelime_skoru)[::-1][:20])

    # --- 2b) YENIDEN SIRALAMA (varsa) -------------------------------
    # Az sayida adayi, soruyla BIRLIKTE okuyan bir modele puanlatip
    # anlam aramasinin sirasini onunla degistiriyoruz.
    #
    # Havuza kelime aramasinin en iyi 3'u de katiliyor. Sebep: kelime
    # koltugu, embedding'in tam ifadeleri kacirmasi yuzunden vardi. Reranker
    # soruyla metni birlikte okudugu icin tam ifadeyi gorup one alabilir --
    # ama ancak aday havuzunda ise. Havuza katmadan "reranker kelime
    # koltugunun yerini alir mi" sorusu olculemezdi.
    rerank_skorlari = {}
    if yeniden_sirala and motor.get("reranker") is not None:
        havuz = list(anlam_sirasi[:aday_sayisi])
        for i in kelime_sirasi[:3]:
            if kelime_skoru[i] > 0 and i not in havuz:
                havuz.append(i)
        # DIKKAT: "metin" DEGIL "embed_metni".
        # embed_metni, maddenin basina hiyerarsi ve basligi ekliyor:
        #   "YARGI > ... > Madde 156 - Askeri Yargitay\n\n<madde metni>"
        # Bu ayrim projenin kayitli kararlarindan biri ve burada da gecerli:
        # mulga bir maddenin METNI neredeyse bos ("(Mulga: 21/1/2017-...)"),
        # butun bilgi BASLIKTA. Ilk denemede "metin" verilmisti ve reranker
        # dort mulga sorusunu birden 5. siraya dusurdu -- haklı olarak, cunku
        # gordugu metinde sorunun konusu hic gecmiyordu.
        # Ayrica adalet gerektiriyor: anlam aramasi da embed_metni goruyor.
        puanlar = motor["reranker"].predict(
            [(soru, kayitlar[i]["embed_metni"]) for i in havuz])
        rerank_skorlari = {i: float(p) for i, p in zip(havuz, puanlar)}
        # Havuz yeni sirasiyla one, havuz disindakiler eski sirasiyla arkaya.
        anlam_sirasi = (sorted(havuz, key=lambda i: -rerank_skorlari[i])
                        + [i for i in anlam_sirasi if i not in havuz])

    # --- 3) SORGU YONLENDIRME ---------------------------------------
    # Kullanici madde numarasini soylediyse anlam aramasinin sansina
    # birakmak gereksiz: o maddeyi dogrudan 1. koltuga oturt.
    #
    # Neden gerekliydi -- olculdu: "Madde 19 ne diyor?" sorusunda 5 koltugun
    # 2'si Gecici Madde 19 ve Gecici Madde 20'ye gidiyordu. Embedding
    # "Madde 19" ile "Gecici Madde 19"u ayirt edemiyor cunku ikisinin de
    # embed_metni'nde 19 var. Gold set genelinde 5 koltuk israf ediliyordu.
    #
    # DIKKAT: recall olculeri bu kusura KORDU -- dogru madde 1. sirada
    # oldugu icin "madde_numarali 5/5 %100" diyorlardi. Ayri bir sayac
    # (eval/01, BOSA GIDEN KOLTUK) gerekti.
    istenen = atif.anilan(soru) if yonlendir else set()
    gecici_istendi = any(t == "gecici" for _, t, _ in istenen)

    yonlendirilen = []
    # sorted: None ile metin karsilastirilamaz, o yuzden anahtarli siralama
    for belge_no, tur, no in sorted(istenen, key=lambda x: (x[0] or "", x[1], x[2])):
        if belge_no is not None:
            adaylar = [(belge_no, tur, no)]
        elif belge:
            # BELGE FILTRESI YONLENDIRMEYE DE UYGULANIR. "Madde 19 ne diyor?"
            # sorusu normalde dort belgeden dordunu birden getiriyor ve 5
            # koltugun 4'unu yiyor. Kullanici belgeyi sectiyse belirsizlik
            # zaten cozulmustur -- sormaya gerek yok.
            adaylar = [(secili_belge_no, tur, no)]
        else:
            # Sorgu hangi belgeyi kastettigini SOYLEMEMIS ("Madde 19").
            # Her belgeden birini getiriyoruz. Tek belge varken bu soru hic
            # yoktu; iki belgede bir tercih yapmak zorundayiz ve "ikisini de
            # goster" en az varsayim yapan secim -- karar kullanicinin.
            adaylar = [(b["belge_no"], tur, no) for b in belgeler.BELGELER.values()]

        bulunanlar = [k for k in adaylar if k in motor["kimlik_indeksi"]]
        if not bulunanlar:
            # Sorulan madde yok. SESSIZCE gecmiyoruz -- kullanici
            # "Madde 500" yazdiysa bunu bilmeli.
            print(f"  ! sorguda gecen {no} numarali madde hicbir belgede bulunamadi")
            continue
        yonlendirilen.extend(motor["kimlik_indeksi"][k] for k in bulunanlar)

    # --- 4) Koltuklari dagit ----------------------------------------
    sonuc = []
    alinanlar = set()

    def elendi(indeks):
        """Sorguda numara varsa ve "gecici" denmediyse gecici maddeler elenir.

        "Madde 19 ne diyor?" diye soran kimse HICBIR gecici maddeyi
        kastetmiyor -- 19'unu da 20'sini de. Gecici maddeler Anayasanin
        gecis hukumleri; numara soruldugunda istenen esas maddedir.
        """
        return (bool(istenen) and not gecici_istendi
                and kayitlar[indeks]["tur"] == "gecici")

    def ekle(indeks, nereden):
        if indeks in alinanlar or len(sonuc) >= toplam:
            return
        if nereden != "yonlendirme" and elendi(indeks):
            return
        alinanlar.add(indeks)
        sonuc.append({
            "kayit": kayitlar[indeks],
            "anlam_skoru": float(anlam_skoru[indeks]),
            "kelime_skoru": float(kelime_skoru[indeks]),
            "nereden": nereden,
            "rerank_skoru": rerank_skorlari.get(indeks),
        })

    # Once yonlendirme -- kullanici numarayi soylediyse tartisma yok
    for indeks in yonlendirilen:
        ekle(indeks, "yonlendirme")

    # Sonra anlam aramasinin ilk N'i -- sirasi hic bozulmadan.
    # Yonlendirme, anlam aramasinin KOTASINDAN yer alir: ikisi de ayni isi
    # yapiyor (konuyla ilgili maddeyi bulmak). Kelime koltuguna dokunmuyoruz,
    # o farkli bir is yapiyor (tam ifade yakalamak) -- yoksa yonlendirme
    # sessizce melez aramayi bozardi.
    # DIKKAT: burada ADAY degil KOLTUK sayiyoruz. anlam_sirasi[:N] diye sabit
    # bir pencere kesmek yanlisti: pencereden elenen aday (gecici madde)
    # pencereyi tuketiyor ama koltugu doldurmuyordu, kelime koltugu one
    # kayiyordu. Kosul len(sonuc) uzerinden olmali.
    for indeks in anlam_sirasi:
        if len(sonuc) >= anlam_koltugu:
            break
        ekle(indeks, "anlam")

    # Sonra kelime aramasinin en iyisi. Ama puani 0 ise verme:
    # 0 demek "hicbir kelime eslesmedi", yani soyleyecek bir seyi yok.
    for indeks in kelime_sirasi:
        # elendi() kontrolu BURADA da gerekli. Yoksa aday gecici bir madde
        # oldugunda ekle() sessizce reddediyor ama break yine calisiyor --
        # kelime koltugu bosa gidiyordu. (Yonlendirme eklenirken cikan hata.)
        if indeks not in alinanlar and kelime_skoru[indeks] > 0 and not elendi(indeks):
            ekle(indeks, "kelime")
            break

    # Hala bos koltuk varsa anlam aramasindan doldur
    for indeks in anlam_sirasi:
        ekle(indeks, "anlam")

    # ATIF TAKIBI: bulunan maddeler baska maddeye atif yapiyorsa onlari da EKLE.
    # Bunlar koltuk almaz, listeye eklenir -- amac eksiksizlik.
    # SADECE en guclu sonuclarin atiflari takip edilir. Zayif bir sonucun
    # atiflarini takip etmek gurultuyu cogaltir.
    # en_fazla_atif = 0 -> ozellik KAPALI. Guard olmadan asagidaki dongu her
    # kaynak icin "sinir doldu" uyarisi basardi; kapatmak gurultu uretmemeli.
    # (Bir ayarin "kapali" degeri, ozelligin sessiz kalmasi demek olmali.)
    eklenen_atif = 0
    for r in (list(sonuc)[:atif_kaynak_sayisi] if en_fazla_atif > 0 else []):
        kayit = r["kayit"]
        # Atif haritasi kimlikle anahtarli ve hedefler de kimlik -- atif
        # BELGE ICINDE kalir (bkz. atif.harita_kur).
        hedef_listesi = sorted(motor["atif_haritasi"].get(belgeler.kimlik(kayit), ()))
        for sira, hedef in enumerate(hedef_listesi):
            if eklenen_atif >= en_fazla_atif:
                # Sinira ulasildi ve hala eklenecek madde var.
                # SESSIZCE atma -- soyle. Sinir sessizce isirmaya baslarsa
                # bilgi kaybettigimizi fark etmeyiz.
                #
                # KALAN HEDEFLERIN HEPSI kaydedilir, sadece ilki degil.
                # Ilk surumde burada tek hedef yazilip break ediliyordu ve
                # arayuzde goruldu: Is Kanunu Madde 25'in hem 21 hem 74
                # numarali hedefi dusuyor, ama yalniz 21 raporlaniyordu.
                # Model cevapta 74'u aninca kullaniciya KIRMIZI "kaynaklarda
                # YOK" rozeti cikiyordu -- duzeltmek icin yola ciktigimiz
                # haksiz suclamanin ta kendisi.
                # Zaten listede olan hedef DUSMEMISTIR; onu sayma.
                for kalan in hedef_listesi[sira:]:
                    k_indeks = motor["kimlik_indeksi"].get(kalan)
                    if k_indeks is None or k_indeks in alinanlar:
                        continue
                    DUSEN_ATIFLAR.append({"kaynak": kayit["kaynak"], "hedef": kalan})
                    print(f"  ! atif siniri ({en_fazla_atif}) doldu, "
                          f"{kayit['kaynak']} -> {kalan[1]} {kalan[2]} eklenemedi")
                break
            indeks = motor["kimlik_indeksi"].get(hedef)
            if indeks is None or indeks in alinanlar:
                continue
            alinanlar.add(indeks)
            sonuc.append({
                "kayit": kayitlar[indeks],
                "anlam_skoru": float(anlam_skoru[indeks]),
                "kelime_skoru": float(kelime_skoru[indeks]),
                "nereden": f"atif({kayit['kaynak']})",
                "rerank_skoru": rerank_skorlari.get(indeks),
            })
            eklenen_atif += 1

    return sonuc
