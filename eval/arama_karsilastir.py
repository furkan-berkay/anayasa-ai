# Uc arama yontemini ayni sorularda karsilastirir:
#   1) anlam aramasi (mevcut sistem)
#   2) kelime aramasi (BM25)
#   3) koltuk ayirma: anlam 4 + kelime 1
#
# Kullanim:  uv run python eval/arama_karsilastir.py

import json
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, "src")
import arama                                  # noqa: E402
import belgeler                               # noqa: E402

# VERI VE MODEL ARAMA MOTORUNDAN GELIYOR.
# Onceden bu betik kendi kopyasini kuruyordu: chunks.jsonl ve embeddings.npy
# yollarini elle yaziyor, kendi kelimele()'sini ve kendi BM25'ini hazirliyordu.
# Tek belge varken zararsizdi. UC BELGE OLUNCA sessizce BOZULDU -- sadece
# Anayasa'yi okuyordu, Basin Kanunu ve Is Kanunu'ndan haberi yoktu.
# Artik arama.yukle() cagiriliyor: ne olculdugu ile ne kullanildigi ayrisamaz.
motor = arama.yukle()
kayitlar = motor["kayitlar"]
vektorler = motor["vektorler"]
bm25 = motor["bm25"]
kelimele = arama.kelimele
model = motor["model"]

sorular = [json.loads(s) for s in open("eval/gold.jsonl", encoding="utf-8") if s.strip()]
soru_vektorleri = model.encode(
    [s["soru"] for s in sorular], normalize_embeddings=True, batch_size=8
)
anlam_skorlari = soru_vektorleri @ vektorler.T

# Her soru icin iki ayri siralama
anlam_sirasi = [list(np.argsort(anlam_skorlari[i])[::-1][:10]) for i in range(len(sorular))]
kelime_sirasi = [list(np.argsort(bm25.get_scores(kelimele(s["soru"])))[::-1][:10]) for s in sorular]


def koltuk_ayir(anlam, kelime, anlam_koltugu=4, toplam=5):
    """Anlam aramasindan ilk N'i al, kalan koltugu kelime aramasina ver."""
    sonuc = []
    for i in anlam[:anlam_koltugu]:
        if i not in sonuc:
            sonuc.append(i)
    for i in kelime:                       # kelime aramasinin en iyisi
        if i not in sonuc:
            sonuc.append(i)
            break
    for i in anlam:                        # hala yer varsa anlamdan doldur
        if len(sonuc) >= toplam:
            break
        if i not in sonuc:
            sonuc.append(i)
    return sonuc[:toplam]


def olc(siralamalar, ad):
    birinci = besinci = 0
    sira_puani = 0.0
    sayi = 0
    tur = defaultdict(lambda: [0, 0])
    kacanlar = []
    for i, soru in enumerate(sorular):
        # KIMLIK ucludur: (belge_no, tur, madde_no). Gold set de bu bicimde
        # tutuluyor ("2709:madde:54"). Onceden sadece madde_no karsilastiriliyordu;
        # uc belgede ("madde", 19) hangi kanunun 19'u belirsiz olurdu.
        beklenen = {belgeler.metinden_kimlik(m) for m in soru["beklenen"]}
        if not beklenen:
            continue
        sayi += 1
        kimlikler = [belgeler.kimlik(kayitlar[j]) for j in siralamalar[i][:5]]
        sira = next((r for r, k in enumerate(kimlikler, 1) if k in beklenen), None)
        if sira == 1:
            birinci += 1
        if sira:
            besinci += 1
            sira_puani += 1 / sira
        tur[soru["tur"]][1] += 1
        if sira:
            tur[soru["tur"]][0] += 1
        else:
            kacanlar.append(f"[{soru['tur']}] {soru['soru'][:30]}")
    print(f"\n=== {ad}")
    print(f"  1. sirada bulundu : {birinci}/{sayi}  %{100 * birinci / sayi:.0f}")
    print(f"  Ilk 5'te bulundu  : {besinci}/{sayi}  %{100 * besinci / sayi:.0f}")
    print(f"  Sira puani (MRR)  : {sira_puani / sayi:.3f}")
    print("  Ture gore: " + " · ".join(f"{t} {a}/{b}" for t, (a, b) in sorted(tur.items())))
    print(f"  Kacanlar: {kacanlar or 'YOK'}")


olc(anlam_sirasi, "1) ANLAM ARAMASI  (mevcut sistem)")
olc(kelime_sirasi, "2) KELIME ARAMASI  (BM25)")
olc(
    [koltuk_ayir(anlam_sirasi[i], kelime_sirasi[i]) for i in range(len(sorular))],
    "3) KOLTUK AYIRMA  (anlam 4 + kelime 1)",
)
print()
