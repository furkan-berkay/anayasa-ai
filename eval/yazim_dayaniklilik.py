# YAZIM DAYANIKLILIK SINAVI -- ayarlarin SECILMEDIGI sorularla
#
# NEDEN VAR: YAZIM_ONEK ve YAZIM_BENZERLIK ayarlari 85 soruluk gold set
# uzerinde secildi ve AYNI 85 soru uzerinde olculdu. Bu asiri uyum
# (overfitting) riskidir: ayarlar o sorulara gore sekillenmis olabilir ve
# sayilar sisik cikar. Kendi sinavini kendi hazirlayan ogrenci.
#
# BU BETIK NE YAPAR: gold set'in DOGRU YAZILMIS sorularini alir ve uzerine
# MAKINEYLE yazim hatasi ekler. Hatalar elle secilmez -- sabit tohumlu
# rastgele uretim. Boylece "duzelticiye uyan hata" secme imkani kalmaz.
#
# DORT GERCEK YAZIM HATASI TURU:
#   dusurme  : "bosanma"  -> "bosnma"
#   yer degis: "bosanma"  -> "bosanam"
#   cift     : "bosanma"  -> "bossanma"
#   sapka    : "bosanma"  -> "bosanma"  (Turkce karakter kaybi)
#
# KELIMENIN ILK HARFI DE BOZULABILIR. Duzelticinin onek kurali "ilk harf
# tutmali" diyor; ilk harfi hic bozmayan bir sinav o kurali kayirmis olurdu.
# Sinav kendi kuralimizi KAYIRMAMALI.
#
# BU OLCUME BAKIP AYAR DEGISTIRILMEZ. Degistirilirse bu sinav da "secildigi
# kume"ye donusur ve elde dogrulanmamis hicbir sey kalmaz.
#
# Kullanim:  uv run python eval/yazim_dayaniklilik.py

import json
import random
import sys

sys.path.insert(0, "src")
import arama                       # noqa: E402
sys.path.insert(0, "eval")
import puanlama                    # noqa: E402
import belgeler                    # noqa: E402

TOHUM = 20261207      # sabit: ayni sinav her kosuda ayni
HATA_SAYISI = 3       # cumle basina kac kelime bozulsun
SAPKA = str.maketrans("şçğıöüŞÇĞİÖÜ", "scgiouSCGIOU")


def bozt(kelime, rast):
    """Tek bir kelimeye tek bir gercekci yazim hatasi uygular."""
    tur = rast.choice(("dusurme", "yer", "cift", "sapka"))
    if tur == "sapka":
        bozuk = kelime.translate(SAPKA)
        if bozuk != kelime:
            return bozuk
        tur = "dusurme"          # sapkasi yoksa baska hata uygula
    i = rast.randrange(len(kelime))
    if tur == "dusurme":
        return kelime[:i] + kelime[i + 1:]
    if tur == "cift":
        return kelime[:i] + kelime[i] + kelime[i:]
    j = min(i, len(kelime) - 2)  # yer degistirme
    return kelime[:j] + kelime[j + 1] + kelime[j] + kelime[j + 2:]


def cumleyi_boz(cumle, rast):
    kelimeler = cumle.split()
    secilebilir = [i for i, k in enumerate(kelimeler) if len(k) >= 5]
    rast.shuffle(secilebilir)
    for i in secilebilir[:HATA_SAYISI]:
        kelimeler[i] = bozt(kelimeler[i], rast)
    return " ".join(kelimeler)


sorular = [json.loads(s) for s in open("eval/gold.jsonl", encoding="utf-8")]
motor = arama.yukle()
rast = random.Random(TOHUM)

# SADECE DOGRU YAZILMIS sorulari boz. Zaten hatali olanlari tekrar bozmak
# "ne olcuyoruz"u bulandirir.
adaylar = [s for s in sorular
           if s["beklenen"] and s["tur"] not in ("yazim_hatali", "cok_yazim_hatali")]

sinav = []
for soru in adaylar:
    bozuk = cumleyi_boz(soru["soru"], rast)
    if bozuk != soru["soru"]:
        sinav.append((soru["soru"], bozuk,
                      {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}))


def sira(metin, beklenen, duzelt):
    kimlikler = [belgeler.kimlik(r["kayit"])
                 for r in arama.ara(motor, metin, yazim_duzelt=duzelt)]
    return next((i for i, k in enumerate(kimlikler, 1) if k in beklenen), None)


print(f"\nSINAV: {len(sinav)} soru, her birine {HATA_SAYISI} makine hatasi "
      f"(tohum {TOHUM})")
print("Bu sorular ayar secilirken KULLANILMADI.\n")

saglam = {q: sira(q, b, True) for q, _, b in sinav}      # bozulmamis hali
bozuk_kapali = {q: sira(z, b, False) for q, z, b in sinav}
bozuk_acik = {q: sira(z, b, True) for q, z, b in sinav}

bulundu = lambda d: sum(1 for s in d.values() if s is not None)
birinci = lambda d: sum(1 for s in d.values() if s == 1)
mrr = lambda d: sum(1 / s for s in d.values() if s) / len(d)

print(f"{'':<34}{'SAGLAM':>9}{'BOZUK':>9}{'BOZUK':>9}")
print(f"{'':<34}{'(tavan)':>9}{'duz.yok':>9}{'duz.var':>9}")
print("-" * 61)
for ad, f in (("Listede bulundu", bulundu), ("1. sirada bulundu", birinci)):
    print(f"  {ad:<32}{f(saglam):>9}{f(bozuk_kapali):>9}{f(bozuk_acik):>9}")
print(f"  {'Sira puani (MRR)':<32}{mrr(saglam):>9.3f}"
      f"{mrr(bozuk_kapali):>9.3f}{mrr(bozuk_acik):>9.3f}")

print()
satir = puanlama.fark_satiri
satir("Duzelticinin kazandirdigi (bulunan)",
      bulundu(bozuk_kapali), bulundu(bozuk_acik), "{:.0f}")
kayip = bulundu(saglam) - bulundu(bozuk_kapali)
geri = bulundu(bozuk_acik) - bulundu(bozuk_kapali)
print(f"\n  Yazim hatasi {kayip} soruyu kaybettirdi; duzeltici {geri} tanesini "
      f"geri getirdi.")
if kayip:
    print(f"  KURTARMA ORANI: %{100 * geri / kayip:.0f}")

bozdu = [q for q in saglam
         if bozuk_kapali[q] is not None and bozuk_acik[q] is None]
print(f"\nDUZELTICININ BOZDUGU ({len(bozdu)} soru: bozuk haliyle buluniyordu, "
      f"duzeltilince bulunamadi)")
for q in bozdu:
    bozuk = next(z for s, z, _ in sinav if s == q)
    print(f"  - {bozuk}")
    print(f"    -> {arama.yazimi_duzelt(bozuk, motor['kelime_dagarcigi'])}")
print()
