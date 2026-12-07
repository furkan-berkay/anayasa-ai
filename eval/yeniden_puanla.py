# YENIDEN PUANLAYICI
#
# Kaydedilmis cevap dosyalarini okur ve ayni 4 olcuyu basar.
# API'ye CIKMAZ, para harcamaz, embedding modeli yuklemez, aramayi
# calistirmaz. Sadece diskteki metinlere bakar.
#
# NEDEN VAR: 03 iki isi birlikte yapiyordu -- cevap URETMEK (pahali, her
# koşuda farkli sonuc) ve cevabi PUANLAMAK (bedava, hep ayni sonuc).
# Puanlama kuralini duzeltip etkisini gormek icin 40 soruyu yeniden
# sordurmak gerekiyordu; cevaplar da degistigi icin degisen sayinin
# duzeltmeden mi modelden mi geldigi anlasilmiyordu. Girdiyi dondurup
# sadece aleti degistirmek bu belirsizligi kaldirir.
#
# Kullanim:
#   uv run python eval/yeniden_puanla.py eval/cevaplar_gpt-5.6-terra.jsonl
#   uv run python eval/yeniden_puanla.py eval/cevaplar_*.jsonl

import json
import sys

sys.path.insert(0, "eval")
import puanlama          # noqa: E402  -- 03 ile AYNI sayaci kullaniyoruz

sys.path.insert(0, "src")
import belgeler                # noqa: E402  -- belge defteri

GEREKEN_ALANLAR = {"soru", "tur", "beklenen", "gonderilen", "cevap"}

def provenans_yaz(kayitlar):
    """Bu cevaplari hangi sistemin urettigini basar.

    Iki dosyanin sayilarini yan yana koymak ancak ayarlar ayniysa
    gecerlidir. Ayarlar kayitta yoksa bunu SESSIZ gecmiyoruz -- yoklugu
    bilmek, yanlis karsilastirmadan iyidir.
    """
    imzalar = []
    for kayit in kayitlar:
        imza = (kayit.get("model"), json.dumps(kayit.get("arama"), sort_keys=True))
        if imza not in imzalar:
            imzalar.append(imza)

    if imzalar == [(None, "null")]:
        print("  Provenans : YOK -- bu dosya provenans eklenmeden once uretildi.")
        print("              Baska bir dosyayla karsilastirirken aramanin ayni")
        print("              olduguna guvenme; kanit yok.")
        return kayitlar[0].get("gold")

    if len(imzalar) > 1:
        print(f"  !! Provenans: bu dosyada {len(imzalar)} FARKLI sistem imzasi var.")

    for model, arama_json in imzalar:
        ayar = json.loads(arama_json) or {}
        print(f"  Provenans : model={model}")
        for ad, deger in ayar.items():
            print(f"              {ad} = {deger}")

    gold = kayitlar[0].get("gold")
    if gold:
        print(f"  Gold set  : {gold['soru_sayisi']} soru, ozet {gold['ozet']}")
    else:
        print("  Gold set  : YOK -- hangi soru kumesi uzerinde olculdugu kayitli degil")
    return gold

# Madde metinleri: 2. olcuyu ikiye ayirmak icin gerekli. Sabit veri, bedava.
chunklar = belgeler.chunklari_oku()
madde_metinleri = puanlama.madde_metinleri(chunklar)

gorulen_goldlar = []       # (dosya, gold ozeti) -- sonda karsilastirilacak

yollar = sys.argv[1:]
if not yollar:
    raise SystemExit("Kullanim: uv run python eval/yeniden_puanla.py <cevaplar.jsonl> ...")

for yol in yollar:
    kayitlar = [json.loads(satir) for satir in open(yol, encoding="utf-8") if satir.strip()]

    eksik = GEREKEN_ALANLAR - set(kayitlar[0]) if kayitlar else GEREKEN_ALANLAR
    if eksik:
        print(f"\n!! {yol} atlandi -- su alanlar yok: {sorted(eksik)}")
        continue

    print(f"\n{'=' * 74}\nDOSYA: {yol}   ({len(kayitlar)} cevap)\n{'=' * 74}")
    gold = provenans_yaz(kayitlar)
    gorulen_goldlar.append((yol, gold["ozet"] if gold else None))
    print()
    # ESKI BICIMLI DOSYA BUTUN KOSUYU COKERTMESIN. Birden fazla dosya
    # verildiginde biri eski bicimliyse digerleri de puanlanamiyordu;
    # ustelik cikti ciplak bir yigin dokumuydu. Tek dosyayi atla, devam et.
    try:
        puanlama.rapor(puanlama.topla(kayitlar, madde_metinleri))
    except ValueError as hata:
        print(f"!! {yol} PUANLANAMADI\n   {hata}")

# DOSYALAR ARASI KARSILASTIRMA GECERLI MI?
# Iki dosyanin sayilarini yan yana koymak, ayni sorular uzerinde olculmus
# olmalarini gerektirir. Gold set buyudukce sayilar dogal olarak degisir:
# bu projede 7 soru eklenince MRR 0.902'den 0.876'ya "dustu" -- sistem
# kotulesmedi, kume degisti. Sessiz gecmiyoruz.
ozetler = {o for _, o in gorulen_goldlar}
if len(gorulen_goldlar) > 1 and len(ozetler) > 1:
    print("=" * 74)
    print("!! DIKKAT: bu dosyalar AYNI gold set uzerinde olculmemis.")
    print("   Sayilarini yan yana koymak gecersiz bir karsilastirmadir.")
    for dosya, ozet in gorulen_goldlar:
        print(f"     {ozet or 'YOK':<14} {dosya}")
    print("=" * 74)
print()
