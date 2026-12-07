# CEVAP PUANLAYICI
#
# gold.jsonl'daki sorulari uctan uca calistirir (arama + yapay zeka) ve
# CEVABI puanlar. Dort sey olculur:
#
#   1. Dogru atif   : cevap beklenen maddeyi andi mi?
#   2. Uydurma atif : gonderilmeyen bir madde numarasi andi mi?
#   3. "Bilmiyorum" : cevabi olmayan soruda durust davrandi mi?
#   4. Mulga uyarisi: kaldirilmis maddede uyardi mi?
#
# ONEMLI: arama icin src/arama.py kullanilir -- programin gercek kodu.
#         puanlama icin eval/puanlama.py kullanilir -- ayni desenleri
#         eval/yeniden_puanla.py da oradan okur, ikisi ayrisamaz.
#
# Kullanim:
#   uv run python eval/cevap_puani.py                        (.env'deki model)
#   uv run python eval/cevap_puani.py gpt-5.6-luna gpt-5.4-mini
#   uv run python eval/cevap_puani.py --rerank        (yeniden siralama ACIK)
#
# --rerank: aramayi yeniden siralama ile calistirir. Ayni gold set uzerinde
# once kapali sonra acik kosarak cevap katmanindaki farki olcmek icin.
# Dosya adina "_rr" eklenir, karistirilmasin.
#
# MALIYET: her model icin ~40 istek. gpt-5.6-luna'da yaklasik 4 sent.
#          Lokal modelde para gitmez ama 15-35 dakika surebilir.

import json
import sys
import time

sys.path.insert(0, "src")
import arama                              # noqa: E402
import belgeler                           # noqa: E402
import cevap                              # noqa: E402  -- ORTAK cevap katmani
import puanlama                           # noqa: E402

GOLD_YOLU = "eval/gold.jsonl"

# SISTEM TALIMATI ARTIK src/cevap.py ICINDE.
# Burada kendi kopyasi vardi ve URUNDEKINDEN AYRILMISTI: 6. kuraldaki
# "Yorum katma; metinde ne yaziyorsa onu aktar." cumlesi burada yoktu.
# Yani bu betigin urettigi butun cevap kalitesi sayilari, kullanicinin
# aldigi sistemden FARKLI bir talimatla olculmustu.


# --- Hazirlik ---------------------------------------------------------
sorular = [json.loads(s) for s in open(GOLD_YOLU, encoding="utf-8")]
# --ilk N: sadece ilk N soruyu sor. GERCEK API ile, ama kurusun onda biri.
# NEDEN VAR: 12 Eylul'de betik 69 sorunun ilkinden sonra bir isim golgelemesi
# yuzunden coktu. Duman testi (testler/olcum_testi.py) kayit BICIMINI kontrol
# ediyor ama bu betigin kendi kodunu calistirmiyor -- bosluk tam oradaydi.
# Once "--ilk 2" ile kos, zincirin tamamini gor, sonra tam kosuyu yap.
if "--ilk" in sys.argv:
    _n = int(sys.argv[sys.argv.index("--ilk") + 1])
    sorular = sorular[:_n]
    print(f"\n*** DENEME KOSUSU: sadece ilk {_n} soru ***")
gold_izi = puanlama.gold_parmak_izi(sorular)   # provenans: hangi soru kumesi
YENIDEN_SIRALA = "--rerank" in sys.argv
motor = arama.yukle(reranker=YENIDEN_SIRALA)
ARAMA_AYARI = arama.ayarlar(
    yeniden_siralama=YENIDEN_SIRALA,
    rerank_modeli=arama.RERANK_MODELI if YENIDEN_SIRALA else None,
)
# Madde metinleri: 2. olcuyu "aktarilmis" / "kaynaksiz" diye ayirmak icin.
madde_metinleri = puanlama.madde_metinleri(motor["kayitlar"])

llm, adres, varsayilan_model = cevap.istemci(zaman_asimi=300.0)
# Provenans dongu disinda, ARAMA_AYARI ile ayni yerde: kosu boyunca degismez.
CEVAP_AYARI = cevap.ayarlar()
# Bayraklari model adlarindan ayikla: "--" ile baslayanlar model degil.
# "--ilk 2" ifadesindeki "2" bir model adi degil; bayragin degeri. Ayikla.
_bayrak_degerleri = {sys.argv[sys.argv.index("--ilk") + 1]} if "--ilk" in sys.argv else set()
modeller = [a for a in sys.argv[1:]
            if not a.startswith("--") and a not in _bayrak_degerleri] or [varsayilan_model]

print(f"\nAdres   : {adres}")
print(f"Modeller: {modeller}")
print(f"Soru    : {len(sorular)}   (gold ozeti {gold_izi['ozet']})")
print(f"Yeniden siralama: {'ACIK' if YENIDEN_SIRALA else 'kapali'}")


def modele_sor(model_adi, mesaj):
    """Ayar merdiveni src/cevap.py icinde -- urunle AYNI cagri."""
    yanit, _, hatalar = cevap.sor(llm, model_adi, mesaj)
    return yanit, (hatalar[-1][1] if yanit is None else None)


for model_adi in modeller:
    print(f"\n{'=' * 74}\nMODEL: {model_adi}\n{'=' * 74}")

    # Ham cevaplari sakla. Bir anomali gorursek tekrar para odemeden bakariz.
    damga = time.strftime("%Y%m%d-%H%M")  # ornek: 20260907-0025
    ek = "_rr" if YENIDEN_SIRALA else ""
    kayit_yolu = f"eval/cevaplar_{model_adi.replace('/', '_')}{ek}_{damga}.jsonl"
    kayit_dosyasi = open(kayit_yolu, "w", encoding="utf-8")

    kayitlar = []              # uretilen cevaplar -- puanlamaya bunlar gider
    hatalar = 0
    toplam_sure = 0.0
    giden_token = gelen_token = 0

    t_basla = time.perf_counter()

    for sira, soru in enumerate(sorular, start=1):
        sonuclar = arama.ara(motor, soru["soru"], yeniden_sirala=YENIDEN_SIRALA)
        kaynaklar = [s["kayit"] for s in sonuclar]
        # KIMLIK UCLU. Burada (tur, madde_no) ikilisi yaziliyordu; kimlik
        # ucluye ciktiginda guncellenmemisti. puanlama.py uc parca bekledigi
        # icin bu betik, 69 sorunun tamamini sorduktan SONRA cokuyordu.
        # SIRA KORUNUR. Burada set vardi ve asagida sorted() ile yaziliyordu;
        # ikisi birlikte KOLTUK SIRASINI yok ediyordu. Kayda bakan biri
        # "hangi madde 1. koltuktaydi, hangisi 5."yi okuyamiyordu -- oysa
        # bu projenin en cok sordugu sorulardan biri tam olarak bu.
        # Puanlama bunu zaten kume olarak okuyor (eval/puanlama.py), yani
        # sirayi korumak hicbir olcumu degistirmez; sadece bilgi ekler.
        gorulen = set()
        gonderilen = []
        for k in kaynaklar:
            kmlk = belgeler.kimlik(k)
            if kmlk not in gorulen:
                gorulen.add(kmlk)
                gonderilen.append(kmlk)
        # Kaynak bicimleme de src/cevap.py icinde -- atif sebebi burada eksikti.
        mesaj = cevap.kullanici_mesaji(sonuclar, soru["soru"])

        t0 = time.perf_counter()
        yanit, hata = modele_sor(model_adi, mesaj)
        toplam_sure += time.perf_counter() - t0

        print(f"  {sira:>2}/{len(sorular)}", end="\r", flush=True)

        if hata is not None:
            hatalar += 1
            continue

        # DIKKAT -- bu degisken "cevap" OLAMAZ: src/cevap.py da o adla import
        # edildi ve bu atama modul duzeyinde. "cevap = ..." yazildigi anda
        # import edilen modul bir METNE donusuyor ve bir sonraki cevap.sor()
        # cagrisi AttributeError veriyor. 12 Eylul'de yasandi.
        cevap_metni = yanit.choices[0].message.content or ""
        cevap_kaydi = {
            "soru": soru["soru"],
            "tur": soru["tur"],
            "beklenen": soru["beklenen"],
            "gonderilen": [belgeler.kimlik_metni(k) for k in gonderilen],
            "cevap": cevap_metni,
            # PROVENANS: bu cevabi hangi sistem uretti?
            "model": model_adi,
            "arama": ARAMA_AYARI,
            # Kayit "hangi model" diyordu ama "hangi talimat" demiyordu.
            # Talimat degisince eski sayilar karsilastirilamaz hale gelir.
            "cevap_ayari": CEVAP_AYARI,
            "gold": gold_izi,
        }
        kayit_dosyasi.write(json.dumps(cevap_kaydi, ensure_ascii=False) + "\n")
        kayitlar.append(cevap_kaydi)   # ayni kayit hem diske hem puanlayiciya
        giden_token += yanit.usage.prompt_tokens
        gelen_token += yanit.usage.completion_tokens

    kayit_dosyasi.close()
    gecen = time.perf_counter() - t_basla
    print(" " * 20, end="\r")
    print(f"  Ham cevaplar: {kayit_yolu}")

    print(f"  Sure: {gecen:.0f} sn  ({gecen / len(sorular):.1f} sn/soru)"
          f"   Token: {giden_token:,} giden / {gelen_token:,} gelen")
    if hatalar:
        print(f"  !! {hatalar} soruda hata alindi")
    print()
    sonuc = puanlama.topla(kayitlar, madde_metinleri)
    puanlama.rapor(sonuc)
print()
