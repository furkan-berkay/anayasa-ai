# A/B: SORGU YONLENDIRMESI ACIK vs KAPALI
#
# Yonlendirme src/arama.py'de bir PARAMETRE (yonlendir=True/False). Bu
# sayede ayni kosuda iki durumu birlikte olcebiliyoruz -- taban cizgisini
# bir yere yazip hatirlamaya gerek yok, yan yana ciksin.
#
# Bu, madde 4'un dogrulama betigi. Uc sey karsilastirilir:
#   1. sirada bulundu     -- yonlendirme dogru maddeyi one aliyor mu?
#   BOSA GIDEN KOLTUK     -- sorguda numara varken gelen gecici maddeler
#   BAGLAM BUYUKLUGU      -- soru basina kac kaynak (para + modelin dikkati)
#
# UCUNCUSU SART: ilk ikisi iyilesirken ucuncusu kotulesebilir. Bosalan
# koltuga zayif bir madde girer, onun atiflari da takip edilir ve baglam
# buyur. Dar tanimli bir olcu bunu gormez.
#
# Bedava ve deterministik: API'ye cikmaz, sadece embedding modeli yuklenir.
#
# Kullanim:  uv run python eval/ab_yonlendirme.py

import json
import sys

sys.path.insert(0, "src")
import arama                       # noqa: E402
sys.path.insert(0, "eval")
import puanlama                    # noqa: E402  -- ortak yazdirici
import atif                        # noqa: E402
import belgeler                    # noqa: E402

GOLD_YOLU = "eval/gold.jsonl"

sorular = [json.loads(s) for s in open(GOLD_YOLU, encoding="utf-8")]
motor = arama.yukle()


def olc(yonlendir):
    """Gold set'i tek bir ayarla gecer ve uc sayi dondurur."""
    birinci = cevapli = bosa = 0
    kaynak_toplam = 0
    numarali_kaynak = []          # sadece sorguda numara gecen sorular

    for soru in sorular:
        sonuclar = arama.ara(motor, soru["soru"], yonlendir=yonlendir)
        kaynak_toplam += len(sonuclar)

        sorgu_numarali = bool(atif.anilan(soru["soru"]))
        if sorgu_numarali and "geçici" not in soru["soru"].lower():
            bosa += sum(1 for s in sonuclar if s["kayit"]["tur"] == "gecici")
            numarali_kaynak.append(len(sonuclar))

        beklenen = {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}
        if not beklenen:
            continue
        cevapli += 1
        if belgeler.kimlik(sonuclar[0]["kayit"]) in beklenen:
            birinci += 1

    return {
        "birinci": birinci,
        "cevapli": cevapli,
        "bosa": bosa,
        "baglam_ort": kaynak_toplam / len(sorular),
        "numarali_ort": sum(numarali_kaynak) / max(len(numarali_kaynak), 1),
        "numarali_sayi": len(numarali_kaynak),
    }


kapali = olc(False)
acik = olc(True)

print(f"\n{len(sorular)} soru  |  sorguda numara gecen: {acik['numarali_sayi']}\n")
print(f"{'':<34}{'KAPALI':>10}{'ACIK':>10}   fark")
print("-" * 66)


satir = puanlama.fark_satiri   # ortak yazdirici: eval/puanlama.py


satir("1. sirada bulundu", kapali["birinci"], acik["birinci"], "{:.0f}")
satir("Bosa giden koltuk", kapali["bosa"], acik["bosa"], "{:.0f}", tersi_iyi=True)
satir("Baglam: tum sorular (ort)", kapali["baglam_ort"], acik["baglam_ort"], tersi_iyi=True)
satir("Baglam: numarali sorular (ort)", kapali["numarali_ort"], acik["numarali_ort"], tersi_iyi=True)
print()
