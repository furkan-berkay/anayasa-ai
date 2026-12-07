# A/B: YAZIM DUZELTME ACIK vs KAPALI
#
# NEDEN VAR: Eylul'de yazim duzeltme "yapilmadi, bilincli karar" diye
# kapatilmisti. Gerekce: "11 yazim hatali sorudan 10'u zaten calisiyor,
# hedef 1 soru." 7 Aralik'ta o gerekce curudu -- gold set'teki yazim hatali
# sorularin her birinde TEK hata var, gercek kullanici bir cumlede uc hata
# yapiyor ve o zaman arama tamamen kayiyor.
#
# OLCULEN UC SEY -- ucu de ayni anda bakilmali:
#   1. KAZANC  -- cok hatali sorularda dogru madde geliyor mu?
#   2. ZARAR   -- CALISAN sorular bozuldu mu?  <- ASIL RISK
#   3. NE DEGISTI -- hangi kelime neye cevrildi? Sayilara bakmadan once
#                    buna bakilmali: makul olmayan bir degisim, sansla
#                    iyi bir sayi uretebilir.
#
# 2 NUMARA NEDEN ASIL RISK: duzeltici "tanimadigim kelimeyi en yakinina
# cevir" diye calisiyor. Hukuk metninde gecmeyen GUNLUK kelimeler de
# tanimsizdir ("diyor", "kactir"). Onlari bir hukuk terimine cevirmek
# calisan bir sorguyu bozar. Bu betigin isi o zarari GORUNUR kilmak.
#
# Bedava ve deterministik: API'ye cikmaz, sadece embedding modeli yuklenir.
#
# Kullanim:  uv run python eval/ab_yazim.py

import json
import sys

sys.path.insert(0, "src")
import arama                       # noqa: E402
sys.path.insert(0, "eval")
import puanlama                    # noqa: E402  -- ortak yazdirici
import belgeler                    # noqa: E402

GOLD_YOLU = "eval/gold.jsonl"

sorular = [json.loads(s) for s in open(GOLD_YOLU, encoding="utf-8")]
motor = arama.yukle()


def olc(yazim_duzelt):
    """Gold set'i tek bir ayarla gecer; her soru icin dogru maddenin sirasi."""
    siralar = {}
    for soru in sorular:
        beklenen = {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}
        if not beklenen:
            continue
        sonuclar = arama.ara(motor, soru["soru"], yazim_duzelt=yazim_duzelt)
        kimlikler = [belgeler.kimlik(r["kayit"]) for r in sonuclar]
        siralar[soru["soru"]] = next(
            (i for i, k in enumerate(kimlikler, 1) if k in beklenen), None)
    return siralar


# --- 3) NE DEGISTI: sayilardan ONCE bak -----------------------------
print(f"\nGOLD SET: {len(sorular)} soru\n")
print("=" * 70)
print("DUZELTICININ YAPTIGI DEGISIKLIKLER")
print("=" * 70)
degisen = 0
for soru in sorular:
    yeni = arama.yazimi_duzelt(soru["soru"], motor["kelime_dagarcigi"])
    if yeni != soru["soru"]:
        degisen += 1
        print(f"  {soru['soru']}")
        print(f"  -> {yeni}")
print(f"\n  {degisen}/{len(sorular)} soru degisti, "
      f"{len(sorular) - degisen} soruya dokunulmadi.\n")

kapali = olc(False)
acik = olc(True)

bulundu = lambda d: sum(1 for s in d.values() if s is not None)
birinci = lambda d: sum(1 for s in d.values() if s == 1)
mrr = lambda d: sum(1 / s for s in d.values() if s) / len(d)

print("=" * 70)
print(f"{'':<34}{'KAPALI':>10}{'ACIK':>10}   fark")
print("-" * 66)
satir = puanlama.fark_satiri        # ortak yazdirici: eval/puanlama.py
satir("Listede bulundu", bulundu(kapali), bulundu(acik), "{:.0f}")
satir("1. sirada bulundu", birinci(kapali), birinci(acik), "{:.0f}")
satir("Sira puani (MRR)", mrr(kapali), mrr(acik), "{:.3f}")

# --- 1 ve 2) KAZANC ve ZARAR, soru soru ----------------------------
kazanc = [s for s in kapali if kapali[s] is None and acik[s] is not None]
zarar = [s for s in kapali if kapali[s] is not None and acik[s] is None]
geriledi = [s for s in kapali
            if kapali[s] and acik[s] and acik[s] > kapali[s]]

print("\n" + "=" * 70)
print(f"KAZANC  ({len(kazanc)} soru: once bulunamiyordu, simdi buluniyor)")
for s in kazanc:
    print(f"  + {acik[s]}. sira  {s}")
print(f"\nZARAR   ({len(zarar)} soru: once buluniyordu, simdi bulunamiyor)")
for s in zarar:
    print(f"  - {kapali[s]}. siradaydi  {s}")
print(f"\nGERILEME ({len(geriledi)} soru: hala buluniyor ama daha geride)")
for s in geriledi:
    print(f"  ~ {kapali[s]}. -> {acik[s]}. sira  {s}")
print()
