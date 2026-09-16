# A/B: YENIDEN SIRALAMA (reranking) -- uc yapi karsilastirmasi
#
# HEDEF: 50 sorunun 9'u 1. sirada degil. Ilk 5'te bulma %98 (49/50) ama
# dogru madde en uste cikmiyor. Yeniden siralamanin isi tam olarak bu.
#
# NASIL CALISIR: anlam aramasi soruyu ve maddeyi AYRI AYRI vektore ceviriyor
# ve madde vektoru hesaplanirken soru henuz yoktu. Uzun bir maddede
# (Madde 19: yakalama, tutuklama, sureler, tazminat) her sey tek vektore
# ortalaniyor. Yeniden siralama, az sayida adayi soruyla BIRLIKTE okuyan bir
# modele puanlatir -- puan cifte ozel oldugu icin on hesaplama yapilamaz,
# o yuzden yavas; 198 madde icin kullanilamaz, 10 aday icin kullanilabilir.
#
# OLCULEN UC YAPI:
#   A) KAPALI  -- mevcut sistem (melez arama + koltuk ayirma)
#   B) ACIK    -- yeniden siralama var, kelime koltugu KORUNUYOR
#   C) ACIK    -- yeniden siralama var, kelime koltugu YOK (hepsini reranker siralar)
#
# C NEDEN VAR: kelime koltugu, embedding'in tam ifadeleri kacirmasi yuzunden
# eklenmisti. Reranker soruyla metni birlikte okudugu icin tam ifadeyi
# yakalayabilir -- yani koltugun yerini ALABILIR. Bu bir tahmin; olculmeden
# kabul edilmez. (Aday havuzuna kelime aramasinin ilk 3'u de katiliyor,
# yoksa C'de tam ifade bilgisi tamamen kaybolurdu ve karsilastirma haksiz olurdu.)
#
# BEKLENTI KAYDI (olcumden once yazildi): cevap olcumu "dogru atif 34/34 %100"
# demisti -- yani arama dogru maddeyi getirdiginde model onu HER SEFERINDE
# kullandi, 1. sirada mi 3. sirada mi hic fark etmedi. Dolayisiyla siralama
# duzelse bile CEVAPLARIN degismemesi beklenir. Bu bir ogrenme egzersizi;
# olcum "tutma" derse tutulmayacak.
#
# MALIYET: yeniden siralama modeli 2.1 GB, yuklenmesi ~5 sn. Soru basina
# 542 ms (5 aday) / 940 ms (10 aday); kapali halde 15 ms. Bu betik ~2-3 dk.
# API'ye cikmaz, para harcamaz.
#
# Kullanim:  uv run python eval/ab_yeniden_siralama.py

import json
import sys
import time

sys.path.insert(0, "src")
import arama                       # noqa: E402
import belgeler                    # noqa: E402
sys.path.insert(0, "eval")
import puanlama                    # noqa: E402  -- ortak yazdirici

GOLD_YOLU = "eval/gold.jsonl"

sorular = [json.loads(s) for s in open(GOLD_YOLU, encoding="utf-8")]
izi = puanlama.gold_parmak_izi(sorular)
print(f"\nGOLD SET: {izi['soru_sayisi']} soru, ozet {izi['ozet']}")
print("Yeniden siralama modeli yukleniyor (2.1 GB, ~5 sn)...")
motor = arama.yukle(reranker=True)


def olc(etiket, **ayar):
    """Gold set'i tek bir ayarla gecer."""
    birinci = ilk3 = ilk5 = cevapli = 0
    mrr = 0.0
    dusenler = []                  # 1. siradan geri dusen sorular
    t0 = time.perf_counter()

    for soru in sorular:
        sonuclar = arama.ara(motor, soru["soru"], **ayar)
        beklenen = {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}
        if not beklenen:
            continue
        cevapli += 1

        # (tur, no) cifti sart: ("gecici", 7) ile ("madde", 7) farkli seyler
        kimlikler = [belgeler.kimlik(s["kayit"]) for s in sonuclar]
        sira = next((r for r, k in enumerate(kimlikler, 1) if k in beklenen), None)
        if sira is None:
            continue
        mrr += 1 / sira
        if sira == 1:
            birinci += 1
        else:
            dusenler.append((soru["tur"], soru["soru"][:42], sira))
        if sira <= 3:
            ilk3 += 1
        if sira <= arama.TOPLAM_SONUC:
            ilk5 += 1

    sure = (time.perf_counter() - t0) / len(sorular) * 1000
    print(f"  {etiket} bitti ({sure:.0f} ms/soru)")
    return {"birinci": birinci, "ilk3": ilk3, "ilk5": ilk5, "cevapli": cevapli,
            "mrr": mrr / cevapli, "sure": sure, "dusenler": dusenler}


A = olc("A) kapali          ", yeniden_sirala=False)
B = olc("B) acik, koltuk var", yeniden_sirala=True, aday_sayisi=10)
C = olc("C) acik, koltuk yok", yeniden_sirala=True, aday_sayisi=10,
        anlam_koltugu=arama.TOPLAM_SONUC)

for etiket, yeni in (("B) KOLTUK KORUNUYOR", B), ("C) KOLTUK YOK", C)):
    print(f"\n{'=' * 70}\n{etiket}   (A = kapali, mevcut sistem)\n{'=' * 70}")
    print(f"{'':<34}{'A':>10}{'yeni':>10}   fark")
    print("-" * 66)
    puanlama.fark_satiri("1. sirada bulundu", A["birinci"], yeni["birinci"], "{:.0f}")
    puanlama.fark_satiri("Ilk 3'te bulundu", A["ilk3"], yeni["ilk3"], "{:.0f}")
    puanlama.fark_satiri("Ilk 5'te bulundu", A["ilk5"], yeni["ilk5"], "{:.0f}")
    puanlama.fark_satiri("Sira puani (MRR)", A["mrr"], yeni["mrr"], "{:.3f}")
    puanlama.fark_satiri("Soru basina ms", A["sure"], yeni["sure"], "{:.0f}", tersi_iyi=True)

    # ILK 5'TEN CIKANLAR: yeniden siralama bir seyi DISARI atabilir.
    # Sadece "1. siraya cikan" sayisina bakmak bunu gizler.
    a_ilk5 = A["ilk5"]
    if yeni["ilk5"] < a_ilk5:
        print(f"\n  !! DIKKAT: ilk 5'te bulunan soru sayisi DUSTU ({a_ilk5} -> {yeni['ilk5']}).")
        print("     Yeniden siralama, dogru maddeyi disari atmis olabilir.")

print(f"\n{'=' * 70}\n1. SIRADA OLMAYAN SORULAR\n{'=' * 70}")
for etiket, sonuc in (("A) kapali", A), ("B) koltuk var", B), ("C) koltuk yok", C)):
    print(f"\n  {etiket}  ({len(sonuc['dusenler'])} soru)")
    for tur, soru, sira in sonuc["dusenler"]:
        print(f"    {sira}. sirada  [{tur}] {soru}")
print()
