# A/B: ATIF TAKIBI ACIK vs KAPALI
#
# NEDEN VAR: atif takibi 7 Eylul'de eklendi ama kazanci HIC olculmedi.
# Maliyeti biliyoruz (48 sorunun 13'unde ek kaynak, en fazla 8'e cikiyor),
# faydasini bilmiyoruz. Bir ozelligin maliyeti olculu, faydasi olcusuzse o
# ozellik gerekcesiz duruyor demektir.
#
# ATIF TAKIBI OZEL BIR OZELLIK: ekledigi maddeler KOLTUK ALMAZ, listenin
# SONUNA eklenir. Yani hicbir seyi disari atmaz. Bu yuzden:
#   - ilk-5 oranini DEGISTIREMEZ (5 koltuga dokunmuyor)
#   - sadece "beklenen madde listede var mi" sorusunu iyilestirebilir
#   - ve baglami buyutur
# Dolayisiyla dogru soru sudur: KAC SORUYU KURTARDI?
# "Kurtarma" = beklenen madde ilk 5 koltukta YOKTU, atif takibi onu ekledi.
#
# Ikinci soru: atif takibinin ISABETI. Kac madde ekledi, bunlarin kaci
# beklenen maddeydi? Geri kalani baglam sismesi.
#
# NOT (kod tekrari hakkinda): bu betik eval/ab_yonlendirme.py'ye benziyor
# ama AYNI seyleri olcmuyor (kurtarma ve isabet oradaki kavramlar degil).
# Ortak iskelet iki kopya halinde duruyor. Bilerek: soyutlama ucuncu
# ornekte yapilir ("rule of three"). Iki ornekten ortak seyi cikarmak,
# henuz gormedigin ucuncu ornege uymayan bir kalip uretme riski tasir.
#
# ILK OLCUM YANLIS TERAZIYDI -- kayda gecsin: bu betik once sadece retrieval
# olculerine bakiyordu (ilk-5, MRR, kurtarma) ve atif takibi icin "saf
# maliyet, sifir fayda" dedi: 18 madde eklendi, 0'i beklenen maddeydi.
#
# Ama atif takibi retrieval'i iyilestirmek icin eklenmemisti. Gerekcesi
# eksiksizlik / DOGRULANABILIRLIK: Madde 28 gonderildiginde metni "26 ve 27
# nci maddeleri hukumleri uygulanir" diyor; model bunu aktarirsa metnini hic
# gormedigimiz bir maddeye atif yapmis olur.
#
# O yuzden asil olcu: DOGRULANABILIRLIK ACIGI
#   = gonderilen kaynaklarin metninde atif yapilan ama KENDISI gonderilmemis
#     madde sayisi. Model bunlardan birini anarsa dogrulayamayiz.
# Atif takibi bu sayiyi dusurmeli; ozelligin butun iddiasi bu.
#
# ILKE: bir ozelligi, onun AMACINA uygun olcuyle olc. Eldeki olcu, hazir
# oldugu icin dogru olcu degildir.
#
# Bedava ve deterministik. Kullanim: uv run python eval/ab_atif.py

import json
import sys

sys.path.insert(0, "src")
import arama                       # noqa: E402
sys.path.insert(0, "eval")
import puanlama                    # noqa: E402  -- ortak yazdirici
import atif                        # noqa: E402  -- hukuk metnindeki atiflar
import belgeler                    # noqa: E402  -- kimlik

GOLD_YOLU = "eval/gold.jsonl"

sorular = [json.loads(s) for s in open(GOLD_YOLU, encoding="utf-8")]
motor = arama.yukle()


def olc(en_fazla_atif):
    """Gold set'i tek bir atif ayariyla gecer."""
    ilk5 = herhangi = cevapli = 0
    mrr = 0.0
    kaynak_toplam = 0
    karakter_toplam = 0
    eklenen_toplam = 0             # atif takibinin ekledigi madde sayisi
    eklenen_isabet = 0             # bunlardan kaci beklenen maddeydi
    kurtarilanlar = []             # ilk 5'te yoktu, atif getirdi
    acik_toplam = 0                # dogrulanabilirlik acigi: kac madde
    acik_soru = 0                  # kac soruda acik var
    acik_ornek = []

    for soru in sorular:
        sonuclar = arama.ara(motor, soru["soru"], en_fazla_atif=en_fazla_atif)
        kaynak_toplam += len(sonuclar)
        # Karakter: asil maliyet. "Kac kaynak" kaba bir vekil -- Madde 1
        # 34 karakter, Madde 19 ~2000. Ikisi de "1 kaynak" sayiliyordu.
        karakter_toplam += sum(len(s_["kayit"]["metin"]) for s_ in sonuclar)

        # --- DOGRULANABILIRLIK ACIGI ---
        # Gonderilen her kaynagin metnindeki atiflari topla; bunlardan
        # kendisi gonderilmemis olanlar acigi olusturur.
        gonderilen = {belgeler.kimlik(s["kayit"]) for s in sonuclar}
        # Atif BELGE ICINDE: hedefin belge_no'su kaynaginkiyle ayni.
        anilan_hedefler = set()
        for s_ in sonuclar:
            belge_no = s_["kayit"]["belge_no"]
            anilan_hedefler |= {(belge_no, hedef_tur, n)
                                for hedef_tur, n in atif.hedefler(s_["kayit"]["metin"])}
        acik = {h for h in anilan_hedefler if h not in gonderilen}
        if acik:
            acik_toplam += len(acik)
            acik_soru += 1
            if len(acik_ornek) < 4:
                acik_ornek.append((soru["soru"][:44],
                                   sorted(f"{h[0]}:{h[2]}" for h in acik)))

        beklenen = {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}
        atif_gelenler = [s for s in sonuclar if s["nereden"].startswith("atif")]
        eklenen_toplam += len(atif_gelenler)
        eklenen_isabet += sum(
            1 for s in atif_gelenler
            if belgeler.kimlik(s["kayit"]) in beklenen)

        if not beklenen:
            continue
        cevapli += 1

        # (tur, no) cifti sart: ("gecici", 7) ile ("madde", 7) farkli seyler
        kimlikler = [belgeler.kimlik(s["kayit"]) for s in sonuclar]
        sira = next((r for r, k in enumerate(kimlikler, 1) if k in beklenen), None)
        if sira is None:
            continue
        herhangi += 1
        mrr += 1 / sira
        if sira <= arama.TOPLAM_SONUC:
            ilk5 += 1
        else:
            kurtarilanlar.append((soru["tur"], soru["soru"][:44], sira,
                                  sonuclar[sira - 1]["nereden"]))

    return {
        "ilk5": ilk5, "herhangi": herhangi, "cevapli": cevapli,
        "mrr": mrr / cevapli,
        "baglam": kaynak_toplam / len(sorular),
        "karakter": karakter_toplam / len(sorular),
        "eklenen": eklenen_toplam, "isabet": eklenen_isabet,
        "kurtarilanlar": kurtarilanlar,
        "acik_toplam": acik_toplam, "acik_soru": acik_soru,
        "acik_ornek": acik_ornek,
    }


kapali = olc(0)
acik = olc(arama.EN_FAZLA_ATIF)

print(f"\n{len(sorular)} soru  |  {acik['cevapli']} tanesinin cevabi var\n")
print(f"{'':<34}{'KAPALI':>10}{'ACIK':>10}   fark")
print("-" * 66)


satir = puanlama.fark_satiri   # ortak yazdirici: eval/puanlama.py


satir("Ilk 5 koltukta bulundu", kapali["ilk5"], acik["ilk5"], "{:.0f}")
satir("Listede bulundu (her yer)", kapali["herhangi"], acik["herhangi"], "{:.0f}")
satir("Sira puani (MRR)", kapali["mrr"], acik["mrr"], "{:.3f}")
satir("Baglam: kaynak sayisi", kapali["baglam"], acik["baglam"], tersi_iyi=True)
satir("Baglam: KARAKTER (asil maliyet)", kapali["karakter"], acik["karakter"],
      "{:,.0f}", tersi_iyi=True)
print()
satir("DOGRULANABILIRLIK ACIGI (madde)", kapali["acik_toplam"], acik["acik_toplam"],
      "{:.0f}", tersi_iyi=True)
satir("  acik olan soru sayisi", kapali["acik_soru"], acik["acik_soru"],
      "{:.0f}", tersi_iyi=True)

print(f"\nATIF TAKIBININ ISABETI  (acikken)")
print(f"  {acik['eklenen']} madde eklendi, bunlardan {acik['isabet']} tanesi beklenen maddeydi")
if acik["eklenen"]:
    print(f"  isabet orani: %{100 * acik['isabet'] / acik['eklenen']:.0f}"
          f"   -- geri kalani baglam sismesi")

print("\nKALAN ACIK  (acikken -- atif takibi sadece ilk 3 kaynagi izliyor,"
      " en fazla 3 madde ekliyor)")
for soru_metni, maddeler in acik["acik_ornek"]:
    print(f"  - {soru_metni:<46} {maddeler}")

print("\nKURTARILAN SORULAR  (beklenen madde ilk 5'te yoktu, atif getirdi)")
if acik["kurtarilanlar"]:
    for tur, soru, sira, nereden in acik["kurtarilanlar"]:
        print(f"  [{tur}] {soru}")
        print(f"      {sira}. sirada, {nereden} sayesinde")
else:
    print("  Yok -- atif takibi hicbir soruyu kurtarmadi.")
print()
