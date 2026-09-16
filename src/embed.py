# chunk dosyasi -> vektor dosyasi   (BELGE BASINA)
# Her maddenin embed_metni'ni 1024 boyutlu bir vektore cevirir ve diske yazar.
#
# Neden diske yaziyoruz: model yuklemek + maddeleri islemek her seferinde
# ~15 saniye. Bir kez uretip saklamak, sonraki her denemeyi aninda baslatir.
#
# NEDEN BELGE BASINA AYRI DOSYA: yollar eskiden koda gomuluydu. Boyle bir
# betik "sadece tek bir sey uretebilen" bir arac olur; ikinci belge geldiginde
# ya birincinin ciktisini siler ya da elle kopyalanir. Simdi belge defterinden
# (src/belgeler.py) okuyor. arama.py bu dosyalari SIRAYLA birlestirip
# yukluyor -- kayit i, vektor satiri i olmak zorunda.
#
# Kullanim:
#   uv run python src/embed.py            (anayasa)
#   uv run python src/embed.py basin
#   uv run python src/embed.py hepsi      (sirayla hepsi)

import json
import sys
import time

import numpy as np
from sentence_transformers import SentenceTransformer

import belgeler

MODEL_ADI = "BAAI/bge-m3"

secim = sys.argv[1] if len(sys.argv) > 1 else "anayasa"
anahtarlar = list(belgeler.BELGELER) if secim == "hepsi" else [secim]
for a in anahtarlar:
    if a not in belgeler.BELGELER:
        raise SystemExit(f"Bilinmeyen belge: {a}. Seçenekler: {list(belgeler.BELGELER)} + 'hepsi'")

# --- Modeli BIR KEZ yukle (birden fazla belge islenebilir) -----------
t0 = time.time()
model = SentenceTransformer(MODEL_ADI, device="mps")
print(f"Model yuklendi   : {time.time() - t0:.1f} sn   ({MODEL_ADI})")
print(f"Max token        : {model.max_seq_length}\n")

for anahtar in anahtarlar:
    BELGE = belgeler.BELGELER[anahtar]
    print(f"{'=' * 60}\n{BELGE['belge_adi']}\n{'=' * 60}")

    with open(BELGE["chunk"], encoding="utf-8") as dosya:
        kayitlar = [json.loads(satir) for satir in dosya if satir.strip()]
    metinler = [kayit["embed_metni"] for kayit in kayitlar]
    print(f"Okunan chunk     : {len(kayitlar)}")

    t0 = time.time()
    vektorler = model.encode(
        metinler,
        normalize_embeddings=True,   # boyu 1'e sabitle -> benzerlik = ic carpim
        batch_size=8,                # 8'erli gruplar halinde GPU'ya gonder
        show_progress_bar=True,
    )
    print(f"Embedding suresi : {time.time() - t0:.1f} sn")

    np.save(BELGE["vektor"], vektorler)

    boylar = np.linalg.norm(vektorler, axis=1)
    print(f"Sekil            : {vektorler.shape}   (satir = madde, kolon = boyut)")
    print(f"Veri tipi        : {vektorler.dtype}")
    print(f"Boyut            : {vektorler.nbytes / 1024:.0f} KB")
    print(f"Vektor boylari   : min {boylar.min():.4f} / max {boylar.max():.4f}   (1.0000 olmali)")
    print(f"Satir sayisi esit mi (chunk vs vektor): {len(kayitlar) == vektorler.shape[0]}")
    print(f"Yazildi          : {BELGE['vektor']}\n")