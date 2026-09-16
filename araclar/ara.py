# Anayasa'da arama yapar. Yapay zeka CALISTIRMAZ -- sadece hangi maddelerin
# bulundugunu gosterir. Bedava ve anlik.
#
# Kullanim:
#   uv run python araclar/ara.py "kişi dokunulmazlığı hangi maddede"
#   uv run python araclar/ara.py                  -> etkilesimli mod

import sys

sys.path.insert(0, "src")   # arama.py src/ klasorunde
import arama                # noqa: E402

motor = arama.yukle()
print(f"Hazir: {len(motor['kayitlar'])} madde\n")


def goster(soru):
    """Soruyu arar ve bulunan maddeleri ekrana yazar."""
    sonuclar = arama.ara(motor, soru)
    print(f"? {soru}")
    print(f"  ({len(sonuclar)} madde bulundu)\n")
    for sira, sonuc in enumerate(sonuclar, start=1):
        kayit = sonuc["kayit"]
        isaret = "  [YÜRÜRLÜKTEN KALDIRILMIŞ]" if kayit["mulga"] else ""
        print(f"  {sira}. [{sonuc['nereden']:<18}] anlam {sonuc['anlam_skoru']:.3f}"
              f"  kelime {sonuc['kelime_skoru']:5.2f}   {kayit['kaynak']}{isaret}")
        print(f"     {kayit['madde_basligi'] or '(başlıksız)'}")
        print(f"     {kayit['metin'][:150]}")
        print()


if len(sys.argv) > 1:
    goster(" ".join(sys.argv[1:]))
else:
    print("Soru yaz ve Enter'a bas. Cikmak icin bos Enter.")
    while True:
        try:
            soru = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not soru:
            break
        goster(soru)
