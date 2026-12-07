# anayasa-ai

Türk mevzuatı üzerinde çalışan, **kaynak gösteren ve kendi cevabını denetleyen**
bir soru-cevap sistemi (RAG).

Soruyu yazarsın; sistem 1.410 madde arasından en uygun olanları bulur, bir dil
modeline verir, gelen cevapta anılan **her madde numarasını tek tek doğrular**
ve kullanılan maddelerin tam metnini gösterir.

Belgeler: **Türkiye Cumhuriyeti Anayasası** (2709) · **Basın Kanunu** (5187) ·
**İş Kanunu** (4857) · **Türk Medeni Kanunu** (4721).

> **English summary.** A source-grounded question answering system (RAG) over
> Turkish legislation: the Constitution, the Press Law and the Labour Law
> and the Civil Code (1,410 articles). Hybrid retrieval (dense embeddings + BM25, with a reserved
> seat for lexical matches), query routing for explicit article references, and
> citation following. Every claim the model makes is checked by the program, not
> trusted: cited article numbers are resolved against the sources that were
> actually sent, and repealed articles are flagged by code rather than by prompt.
> Measured on a 69-question gold set: **98% recall@5**, **0/69 fabricated
> citations**, **6/6 correct "I don't know"** answers. Turkish codebase and
> comments.

---

## Ne gösterir

```bash
uv run python src/sor.py "Basın özgürlüğünün sınırları nelerdir?"
```

```
BULUNAN MADDELER   (bulan arama | anlam benzerligi | kelime puani)
  1. [anlam ] anlam 0.712  kelime 10.87   Basın Kanunu Madde 3
     Basın özgürlüğü
  2. [anlam ] anlam 0.678  kelime  2.85   Anayasa Madde 28
     X. Basın ve yayımla ilgili hükümler A. Basın hürriyeti
  3. [anlam ] anlam 0.629  kelime  0.00   Anayasa Madde 26
     VIII. Düşünceyi açıklama ve yayma hürriyeti
  4. [anlam ] anlam 0.608  kelime  3.94   Basın Kanunu Madde 1
  5. [kelime] anlam 0.440  kelime  5.36   Anayasa Madde 65
  6. [atif(Anayasa Madde 28)] anlam 0.543  kelime  0.00   Anayasa Madde 27

CEVAP
  Basın özgürlüğü Basın Kanunu Madde 3'te düzenlenmiştir...

ATIF KONTROLÜ  (cevapta anılan her madde numarası denetlendi)
  [DOĞRU]   Basın Kanunu Madde 3     kaynaklar arasında
  [DOĞRU]   Anayasa Madde 28         kaynaklar arasında
```

Üçüncü sıraya dikkat: **Anayasa Madde 26 kelime puanı 0,00** ile geldi — soruda
geçen hiçbir kelime o maddede yok. Anlam araması onu yine de buldu. Altıncı sıra
ise hiç aranmadı; Madde 28 ona atıf yaptığı için eklendi.

Web arayüzü:

```bash
uv run streamlit run src/arayuz.py
```

Ekran sırasıyla: **mülga uyarısı → cevap → atıf kontrolü → kaynak kartları**.

---

## Kurulum

```bash
uv sync
cp .env.ornek .env        # icine kendi API anahtarini yaz
uv run python src/sor.py "Grev hakkı hangi maddede düzenlenir?"

# Sadece tek bir kanunda ara
uv run python src/sor.py --belge=medeni "Nafaka şartları nelerdir?"
```

İlk çalıştırmada embedding modeli (`BAAI/bge-m3`, ~2.2 GB) iner. Sonrasında
arama tamamen lokal çalışır; internete yalnızca cevap üretirken çıkılır.

`.env` tek bir isim takımı kullanır (`LLM_ADRES`, `LLM_MODEL`, `LLM_ANAHTAR`).
Kodda "lokal mi bulut mu" diye bir dal **yoktur** — OpenAI, LM Studio ya da
OpenAI-uyumlu herhangi bir servis, yalnız adres farkıyla çalışır.

Veri (madde metinleri ve vektörler) depoda hazır. Yeniden üretmek istersen:

```bash
uv run python src/chunks.py hepsi     # PDF -> madde madde JSONL
uv run python src/embed.py  hepsi     # madde -> vektor
```

---

## Nasıl çalışıyor

```
  soru
    │
    ├─ belge filtresi ───── "sadece Medeni Kanun'da ara" (isteğe bağlı)
    │
    ├─ yazım düzeltme ───── bilinmeyen kelime, korpus dağarcığındaki en
    │                       yakınına çevrilir (ilk harf tutmak şartıyla)
    │
    ├─ sorgu yönlendirme ── soruda "Madde 19" geçiyorsa o madde doğrudan gelir
    │
    ├─ anlam araması ────── bge-m3 vektörleri, kosinüs benzerliği (ilk 4 koltuk)
    │
    ├─ kelime araması ───── BM25, tam ifadeler için (5. koltuk)
    │
    ├─ atıf takibi ──────── bulunan maddeler başka maddeye atıf yapıyorsa
    │                       onlar da eklenir (koltuk almaz, en fazla 5)
    ▼
  5-10 madde ──► dil modeli ──► cevap
                                 │
                                 ├─ mülga uyarısı      (program basar)
                                 ├─ atıf doğrulaması   (program denetler)
                                 └─ kullanılan maddelerin tam metni
```

**Chunk = madde.** Overlap yok. Madde hem anlam hem atıf birimi olduğu için
doğal sınır orası; 1.410 maddenin hiçbiri bölünmedi (medyan 303 karakter, en
uzunu 7.513; modelin penceresi 8.192 token).

**Embedding'e giden metin ≠ gösterilen metin.** Vektör hesaplanırken maddenin
başına hiyerarşi ekleniyor (`TEMEL HAKLAR > Kişinin Hakları > Madde 17 — ...`).
Sebebi ölçüldü: *"kişi dokunulmazlığı"* ifadesi madde metninde geçmiyor, yalnız
başlıkta geçiyor.

---

## Ölçülmüş sonuçlar

85 soruluk gold set (`eval/gold.jsonl`), 4 belge, 1.410 madde.

**Arama** — bedava ve anlık, `uv run python eval/arama_puani.py`

| Ölçü | Sonuç |
|---|---|
| Doğru madde ilk 5'te | **76/79 · %96** |
| Doğru madde ilk 3'te | 73/79 · %92 |
| Doğru madde 1. sırada | 65/79 · %82 |
| Sıra puanı (MRR) | 0.878 |
| Bağlam: ortalama karakter | 4.505 (en fazla 14.024) |

Gold set'e 6 *"çok yazım hatalı"* soru eklendikten (79 → 85) ve yazım
düzeltme açıldıktan sonraki durum.

**Cevap** — `uv run python eval/cevap_puani.py` (~4 sent, ~4 dk)

| Ölçü | Sonuç |
|---|---|
| Doğru atıf | **74/76 · %97** |
| **Uydurma (kaynaksız) atıf** | **0/85** |
| "Bilmiyorum" dürüstlüğü | 5/6 — aşağıya bakın |
| Mülga uyarısı | 5/5 |
| Belge adı yazılmamış | 6/85 — hepsi *belirsiz soru* |
| Aktarılmış atıf | **1/85** (önce 3/85) — kaynak metninde geçen ama gönderilmemiş madde |

`gpt-6.1-terra`, 85 soru, 373 sn, 160.062 giden / 14.210 gelen token.

**"Bilmiyorum" 6/6 → 5/6: gerileme değil, koşu değişkenliği.** Değişen tek
soruya (`"Boşanma davası nasıl açılır?"`) **birebir aynı beş kaynak** gitti;
yani girdi değişmedi, model farklı yazdı. Önceki koşuda cevabın sonuna
*"Davanın nereye açılacağı konusunda verilen metinlerde hüküm
bulunmamaktadır"* eklemişti, bu koşuda eklemedi.

Bu da ölçünün kendi zayıflığını gösterdi: dürüstlük, cevap metninde
*"bulunmamaktadır"* gibi ifadeler aranarak ölçülüyor — ve bu ifadeler
**dolu bir cevabın içindeki bir çekincede** de geçebiliyor.

**Atıf sınırının 3→5 çıkması 85 sorunun 4'ünde kaynakları değiştirdi** —
dördü de İş Kanunu, dördü de daha önce düşürülen maddeleri (74, 66, 21)
kazandı. Aktarılmış atıfın 3'ten 1'e inmesi tam olarak bu.

Model `gpt-6.1-terra`, 79 soru 344 sn, 140.166 giden / 11.909 gelen token.

`"Madde 19 ne diyor?"` sorusunda 19. madde **dört belgede de** var ve soru
hangisini kastettiğini söylemiyor. Bkz. **Bilinen sınırlar**.

**Ölçüm notu — tek koşu yeterli değil.** Kullanılan modeller `temperature=0`
ayarını kabul etmiyor, yani her koşuda biraz farklı yazıyor. Aynı talimatla iki
farklı gün koşulduğunda doğru atıf 60/62 ve 61/62, aktarılmış atıf 0/69 ve 1/69
çıktı. Küçük farklar **gürültü**; sabit kalan sayı anlamlı — uydurma atıf üç
bağımsız koşuda da **0/69**.

Uydurma ile aktarılmış atıfı ayrı saymak bunun için: tek sayıya bakılsaydı
"doğrulanamayan atıf 0'dan 3'e çıktı" diye okunurdu. Oysa üçü de modelin,
eline verilen bir metindeki göndermeyi doğru aktarması.

Her ölçüm kaydı kendi **provenansını** taşır — hangi model, hangi arama ayarları,
hangi sistem talimatı, hangi gold set. İki koşunun sayılarını yan yana koymak
ancak bunlar aynıysa geçerlidir.

---

## Tasarım kararları

Bu projede hiçbir şey "daha iyi olur" diye eklenmedi; her karar ölçüldü.
Üç kez ölçüm *"bunu yapma"* dedi ve yapılmadı.

| Karar | Gerekçe (ölçülmüş) |
|---|---|
| **Vektör veritabanı yok, numpy var** | 379 satırda numpy araması **0,0045 ms**; soruyu vektöre çevirmek ~70 ms. LanceDB kurulup denendi: 8,8 ms — yani darboğaz olmayan yeri yüzlerce kat yavaşlatıyordu. |
| **Yazım düzeltme korpus dağarcığıyla + önek kuralı** | Sadece benzerlik eşiğiyle çalıştırınca 85 sorunun 39'unu değiştirdi ve çoğu saçmaydı (`evime → çevirme`). Yazım hatası kelimenin başını nadiren bozar; ilk harf tutmuyorsa düzeltme reddediliyor. Ölçüldü: bulunan 73 → 76, 1. sıra 60 → 65, bedeli 3-16 ms. |
| **Melez arama "koltuk ayırma", skor karıştırma değil** | RRF ile karıştırmak ilk-5'i yükseltti ama sıra puanını 0,874 → 0,814 düşürdü. Bunun yerine 5 sonucun 4'ü anlam aramasından sırası bozulmadan, 5. koltuk kelime aramasından. |
| **Skor eşiğiyle "bilmiyorum" fikri elendi** | Cevabı olan soruların ortalama skoru 0,623, olmayanların 0,516 — ama aralıklar örtüşüyor. 5 cevapsız soruyu elemek için konması gereken eşik, cevabı olan 10 soruyu da elerdi. |
| **Mülga uyarısı ve atıf kontrolü kodda, promptta değil** | Sistem talimatında büyük harfle "MUTLAKA söyle" yazmasına rağmen bir model mülga uyarısını atladı. Prompt niyet beyan eder, kod garanti verir. |
| **Kimlik üçlü: (belge_no, tür, madde_no)** | Önce sadece numaraydı — "Geçici Madde 7" ile "Madde 7" karıştı. Çifte çıkarıldı; ikinci belge eklenince o da yetmedi: `("madde", 19)` hangi kanunun 19'u? |
| **Arama ve cevap katmanları tek kaynak** | `src/arama.py` ve `src/cevap.py`; hem uygulama hem ölçüm betikleri onları kullanır. Ölçtüğümüz sistem ile kullandığımız sistem yapısal olarak aynı. |
| **Üretme ile puanlama ayrı** | Cevap üretmek pahalı ve tekrarlanamaz (model her koşuda farklı yazar); puanlamak bedava ve tekrarlanabilir. Cevaplar diske yazılır, `eval/yeniden_puanla.py` donmuş girdi üzerinde API'siz çalışır. |
| **Yeniden sıralama var ama varsayılan kapalı** | Aramayı gerçekten iyileştirdi (MRR 0,876 → 0,918) ama cevap katmanında **hiçbir** değişiklik yapmadı — orası zaten doymuştu. Bedeli: arama 16 ms → 1.395 ms. Kod duruyor, ayar kapalı. |

---

## Testler

İki ayrı soru, iki ayrı klasör:

| | Ne sorar | Cevabı |
|---|---|---|
| `eval/` | "Ne kadar iyiyiz?" | Bir sayı — yorum ister |
| `testler/` | "Hâlâ doğru mu?" | Evet / hayır |

```bash
uv run python testler/atif_testi.py     # 13 kontrol
uv run python testler/olcum_testi.py    # 24 kontrol, API'siz
```

İkisi birlikte bir saniyeden kısa sürüyor ve şunları koruyor:

- **Atıf desenlerinin doğruluğu** — Türkçe hukuk metninde madde referansı iki
  ayrı lehçeyle yazılır (*"1 inci, 2 nci ve 3 üncü maddeleri"* vs *"Madde 28"*)
  ve karıştırmak sessiz hataya yol açar.
- **Desenlerin hızı** — eşik 1 saniye. Sağlıklı hâli 0,0001 sn; bir dönem 70 sn
  sürüyordu (üstel geri izleme). Arada dört büyüklük mertebesi var.
- **Kayıt biçimi sözleşmesi** — `eval/cevap_puani.py` yazar, `eval/puanlama.py`
  okur. Bir dönem biri ikili kimlik yazıp diğeri üçlü beklemişti; betik 69 soruyu
  sorup para harcadıktan **sonra** çöküyordu.
- **İsim gölgelemesi** — modül düzeyinde bir modülün adının üzerine yazılması.

---

## Proje yapısı

```
src/         Çalışan sistem
  belgeler.py    Belge defteri: hangi belge, hangi dosya, kimlik kuralları
  chunks.py      PDF -> madde madde JSONL (yazı tipi profiliyle)
  embed.py       Madde -> vektör
  arama.py       Melez arama, sorgu yönlendirme, atıf takibi
  atif.py        Madde referansı desenleri (iki lehçe)
  cevap.py       Sistem talimatı, kaynak biçimleme, LLM çağrısı
  sor.py         Komut satırı programı
  arayuz.py      Streamlit arayüzü

eval/        Ölçüm  — "ne kadar iyiyiz"
  gold.jsonl     69 soruluk sınav, 11 soru türü
  puanlama.py    Puanlamanın tek kaynağı
  arama_puani.py, cevap_puani.py, yeniden_puanla.py, ab_*.py

testler/     Test   — "hâlâ doğru mu"
araclar/     İnceleme araçları (ne_oluyor.py: her adımı tek tek gösterir)
data/        raw/ PDF'ler · processed/ madde metinleri ve vektörler
```

---

## Yeni belge eklemek

`src/belgeler.py` defterine bir satır eklemek yeterli: PDF yolu, kimlik, yazı
tipi profili. Sonra:

```bash
uv run python src/chunks.py <anahtar>
uv run python src/embed.py hepsi
```

Hiyerarşi seviyeleri de defterden gelir. Anayasa ve İş Kanunu iki seviyelidir
(KISIM, BÖLÜM); Medeni Kanun dört (KİTAP, KISIM, BÖLÜM, AYIRIM). Beşinci bir
seviyeli belge gelirse kod değil defter değişir.

Üçüncü kanun (İş Kanunu, 137 madde) hiç gerileme yaratmadı. **Dördüncü
(Medeni Kanun, 1.031 madde) yarattı:** ilk-5 oranı %98'den %96'ya düştü, iki
Anayasa sorusu kayboldu.

**Belge filtresi bunu çözdü.** Doğru belge seçildiğinde kaybolan soruların
hepsi geri geliyor — sıfır zararla:

| | filtresiz | filtreli |
|---|---|---|
| Listede bulundu | 70/73 | **73/73** |
| 1. sırada | 59 | 61 |
| MRR | 0.868 | **0.900** |

Bu bir **tavan ölçümüdür**: her soruda kullanıcının doğru belgeyi seçtiği
varsayılır. Gerçek kullanıcı seçmeyebilir. Tavan yine de değerli — düşük
olsaydı zahmete değmezdi.

---

## Bilinen sınırlar

Dürüst olmak gerekirse, sistemin şu an yapamadıkları:

1. **Belge belirsizliği — filtre seçilmezse duruyor.** `"Madde 19 ne diyor?"` —
   **dört belgede de** 19. madde var. Kullanıcı belge seçmezse sistem
   hepsinden birer tane getirir ve 5 koltuğun 4'ü dolar; *"hangisini
   kastettiniz?"* diye sormaz. Belge seçilince sorun kalmıyor (1 koltuk),
   ama seçmek kullanıcıya bağlı.
2. **Yazım düzeltme hasarın yarısını kurtarıyor.** Bağımsız sınavda
   (`eval/yazim_dayaniklilik.py`, makineyle üretilen hatalar, ayarların
   seçilmediği 61 soru): yazım hatası 11 soruyu kaybettirdi, düzeltici
   6'sını geri getirdi — **%55**. Gold set'in gösterdiğinden zayıf. Ayrıca
   düzeltici bazen madde numarası yönlendirmesini bozabiliyor
   (`"Maded 166"` → `"maddede 166"`).
3. **Norm hiyerarşisi kullanılmıyor.** `belgeler.py`'de `ustunluk` alanı var
   (Anayasa 1, kanunlar 2) ama hiçbir kod onu okumuyor. *"Kanun Anayasa'ya
   aykırı olamaz"* kuralı sisteme girmedi.
4. **Zaman boyutu yok.** *"2015'te bu madde ne diyordu?"* sorulamıyor.
   `degisiklik_notlari` alanı dolu ama kullanılmıyor.
5. **Atıf sınırı (5) nadiren de olsa hâlâ ısırabiliyor.** 85 soruluk ölçümde
   hiç ısırmıyor — sınır 5'te doyuyor. Ama ölçüm kümesi dışında ısırabilir
   (bir maddenin beşten fazla atfı varsa). Artık sessiz değil: arayüz hangi
   maddenin gönderilemediğini yazar ve o madde cevapta anılırsa rozeti
   turuncu olur — kırmızı değil, çünkü eksiklik modelde değil bizde.
6. **Atıf takibi bedelini zor karşılıyor.** Soru başına +%17 bağlam
   maliyetiyle doğrulanabilirlik açığını 98'den 97'ye indiriyor ve hiçbir
   soruyu kurtarmıyor (eklediği 44 maddenin 3'ü beklenen maddeydi).
   Soru bazında kazanıyor (38 → 31) — o yüzden duruyor, ama bedava değil.

---

## Bu bir hukuk danışmanlığı aracı değildir

Öğrenme amaçlı bir RAG projesidir. Metinler `mevzuat.gov.tr`'den alınmıştır ama
**güncel olduğu garanti edilmez**; mevzuat değişir, bu depodaki PDF'ler
değişmez. Sistem yürürlükten kaldırılmış maddeleri işaretler, fakat bunu
yalnızca PDF'in kendi ibarelerine bakarak yapar.

Boşanma, nafaka, velayet, iş sözleşmesi gibi konularda buradaki çıktıya
dayanarak karar vermeyin. Hukuki bir sorunuz varsa avukata danışın.

---

## Ortam

Python 3.12 · `uv` · PyTorch (Apple Silicon'da MPS) · `sentence-transformers`
(`BAAI/bge-m3`) · `rank_bm25` · `openai` (OpenAI-uyumlu her servis) ·
`streamlit` · `pymupdf`

---

## Lisans

[MIT](LICENSE)
