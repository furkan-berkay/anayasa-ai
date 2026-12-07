# A/B: BELGE FILTRESI -- "sadece su kanunda ara"
#
# NEDEN VAR: dorduncu belge (Medeni Kanun, 1031 madde) eklenince iki Anayasa
# sorusu kayboldu. Koltuk sayisini artirmak denendi ve REDDEDILDI: baglam
# %44 buyudu, bir soru kurtuldu. Belge filtresi bu sorunun dogru cozumu
# olarak isaretlenmisti ama hic olculmemisti. Bu betik onu olcuyor.
#
# BU OLCUM BIR TAVAN OLCUMUDUR -- bunu okurken aklinda tut:
# Her soruda "kullanici DOGRU belgeyi secti" varsayiliyor (gold set'teki
# beklenen maddenin belgesi). Gercek kullanici yanlis secebilir ya da hic
# secmeyebilir. Yani buradaki sayilar filtrenin EN IYI ihtimalle ne
# kazandirdigini soyler, ortalama kullaniciya ne kazandirdigini DEGIL.
# Tavan olcumu yine de degerli: tavan dusukse zahmete degmez.
#
# IKI BELGELI SORULAR DISARIDA: beklenen maddeleri iki ayri kanundaysa
# ("Aile hem Anayasa'da hem Medeni Kanun'da") tek belgeye filtrelemek
# sorunun kendisini bozar. Onlar ayrica sayiliyor.
#
# Bedava ve deterministik: API'ye cikmaz.
#
# Kullanim:  uv run python eval/ab_belge.py

import json
import sys

sys.path.insert(0, "src")
import arama                       # noqa: E402
sys.path.insert(0, "eval")
import puanlama                    # noqa: E402  -- ortak yazdirici
import belgeler                    # noqa: E402

sorular = [json.loads(s) for s in open("eval/gold.jsonl", encoding="utf-8")]
motor = arama.yukle()

# belge_no -> defter anahtari ("2709" -> "anayasa")
NO_ANAHTAR = {b["belge_no"]: a for a, b in belgeler.BELGELER.items()}


def olc(filtre_uygula):
    """Her soru icin dogru maddenin sirasi + baglam buyuklugu."""
    siralar, karakter, kaynak = {}, 0, 0
    sayilan = 0
    for soru in sorular:
        beklenen = {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}
        if not beklenen:
            continue
        belgeleri = {k[0] for k in beklenen}
        # Iki belgeli soruyu filtreleyemeyiz -- disarida birak.
        if len(belgeleri) != 1:
            continue
        sayilan += 1
        belge = NO_ANAHTAR[belgeleri.pop()] if filtre_uygula else None
        sonuclar = arama.ara(motor, soru["soru"], belge=belge)
        # DEGISMEZLIK KONTROLU -- motor zaten yuklu oldugu icin bedava.
        # Filtre acikken BASKA belgeden madde gelmesi sessiz bir kusurdur:
        # kullanici "sadece burada ara" dedi, biz baska yere baktik.
        # Atif takibi de belge icinde kalmak zorunda (bkz. atif.harita_kur).
        if belge:
            yabanci = [r["kayit"]["kaynak"] for r in sonuclar
                       if r["kayit"]["belge_no"] != belgeler.BELGELER[belge]["belge_no"]]
            assert not yabanci, f"FILTRE SIZDIRDI ({belge}): {yabanci}"
        kimlikler = [belgeler.kimlik(r["kayit"]) for r in sonuclar]
        siralar[soru["soru"]] = next(
            (i for i, k in enumerate(kimlikler, 1) if k in beklenen), None)
        kaynak += len(sonuclar)
        karakter += sum(len(r["kayit"]["metin"]) for r in sonuclar)
    return siralar, karakter / sayilan, kaynak / sayilan, sayilan


kapali, k_kar, k_kay, sayilan = olc(False)
acik, a_kar, a_kay, _ = olc(True)

bulundu = lambda d: sum(1 for s in d.values() if s is not None)
birinci = lambda d: sum(1 for s in d.values() if s == 1)
mrr = lambda d: sum(1 / s for s in d.values() if s) / len(d)

print(f"\n{len(sorular)} sorunun {sayilan} tanesi TEK belgeye ait (olculen)")
print("TAVAN OLCUMU: her soruda dogru belge secildigi varsayiliyor.\n")
print(f"{'':<34}{'FILTRESIZ':>10}{'FILTRELI':>10}   fark")
print("-" * 66)
satir = puanlama.fark_satiri
satir("Listede bulundu", bulundu(kapali), bulundu(acik), "{:.0f}")
satir("1. sirada bulundu", birinci(kapali), birinci(acik), "{:.0f}")
satir("Sira puani (MRR)", mrr(kapali), mrr(acik), "{:.3f}")
satir("Baglam: kaynak sayisi", k_kay, a_kay, tersi_iyi=True)
satir("Baglam: KARAKTER", k_kar, a_kar, "{:,.0f}", tersi_iyi=True)

kazanc = [s for s in kapali if kapali[s] is None and acik[s] is not None]
zarar = [s for s in kapali if kapali[s] is not None and acik[s] is None]
yukseldi = [s for s in kapali if kapali[s] and acik[s] and acik[s] < kapali[s]]

print(f"\nKAZANC   ({len(kazanc)} soru: once bulunamiyordu, simdi buluniyor)")
for s in kazanc:
    print(f"  + {acik[s]}. sira  {s}")
print(f"\nZARAR    ({len(zarar)} soru)")
for s in zarar:
    print(f"  - {kapali[s]}. siradaydi  {s}")
print(f"\nYUKSELDI ({len(yukseldi)} soru: zaten buluniyordu, one geldi)")
for s in yukseldi[:12]:
    print(f"  ^ {kapali[s]}. -> {acik[s]}. sira  {s}")
print()
