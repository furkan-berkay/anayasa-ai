import streamlit as st
import arama
import cevap
import atif
import belgeler

# Baslik tek belge doneminden kalmaydi ("Anayasa Asistani") ve dort belge
# yuklenirken yanlis bir soz veriyordu. Belge adlari defterden okunuyor:
# yeni belge eklenince burasi kendiliginden dogru kalir.
st.title("Mevzuat Asistanı")


@st.cache_resource
def motoru_yukle():
    return arama.yukle()


@st.cache_resource
def llm_baglantisi():
    # Bir AG BAGLANTISI -- veri degil, kaynak. cache_resource bunun icin.
    return cevap.istemci()

@st.cache_data(show_spinner=False, ttl="1h", max_entries=50)
def cevap_uret(_llm, model_adi, mesaj):
    """Ayni soru + ayni kaynaklar -> ikinci kez para odeme.

    ANAHTAR: (model_adi, mesaj). mesaj hem soruyu hem gonderilen maddelerin
    metnini iceriyor, yani arama sonucu degisirse yeniden sorulur.
    _llm basindaki alt cizgi "bunu anahtara katma" demek.

    cache_data, cache_resource DEGIL: saklanan sey VERI. O yuzden yanit
    nesnesini degil, icinden cikardigimiz duz degerleri donduruyoruz.
    """
    yanit, kacinci, hatalar = cevap.sor(_llm, model_adi, mesaj)
    if yanit is None:
        return None, str(hatalar[-1][1]), 0, 0
    return (yanit.choices[0].message.content or "", None,
            yanit.usage.prompt_tokens, yanit.usage.completion_tokens)

motor = motoru_yukle()
st.caption(f"{len(motor['kayitlar'])} madde · "
           + " · ".join(belgeler.kisa_adlar()))

# BELGE FILTRESI. Olculdu (eval/ab_belge.py): dogru belge secildiginde
# kalan uc arama basarisizliginin UCU BIRDEN kapaniyor, sifir zararla.
# Varsayilan "Hepsi" -- kullanici bir sey secmek ZORUNDA degil, cunku
# sistem zaten cogu zaman dogru belgeye gidiyor. Filtre bir garanti,
# bir mecburiyet degil.
HEPSI = "Hepsi"
secenekler = [HEPSI] + [b["kisa_ad"] for b in belgeler.BELGELER.values()]
secim = st.selectbox("Nerede aransın?", secenekler)
# Kisa addan defter anahtarina don: ara() anahtari bekliyor.
belge = next((a for a, b in belgeler.BELGELER.items()
              if b["kisa_ad"] == secim), None)

soru = st.text_input("Sorunuz:")

if soru:
    sonuclar = arama.ara(motor, soru, belge=belge)
    if belge:
        st.caption(f"Yalnızca **{secim}** içinde arandı.")

    # ara(), atif sinirina takilip dusurdugu maddeleri DUSEN_ATIFLAR'a yazar.
    # Ayni bilgi print() ile de basiliyor ama Streamlit o ciktiyi yutuyor --
    # yani arayuzde "sinir sessizce isirmasin" ilkesi hic calismiyordu.
    dusenler = list(arama.DUSEN_ATIFLAR)

    # MULGA UYARISINI PROGRAM BASAR -- kimsenin iyi niyetine birakilmaz.
    # Cevabin USTUNDE duruyor: kullanici cevabi okumadan once gormeli.
    mulgalar = [s["kayit"] for s in sonuclar if s["kayit"]["mulga"]]
    if mulgalar:
        st.warning(
            "**Aşağıdaki maddeler yürürlükten kaldırılmıştır** — bu hükümler "
            "artık geçerli değildir.\n\n"
            + "\n".join(f"- {k['kaynak']} — {k['madde_basligi']}" for k in mulgalar),
            icon=":material/warning:",
        )

    if dusenler:
        st.info(
            "**Atıf sınırı doldu.** Aşağıdaki maddeler, gönderilen "
            "kaynakların metninde anıldığı hâlde yapay zekâya "
            "**gönderilemedi** — cevapta anılırlarsa denetlenemezler.\n\n"
            + "\n".join(f"- {d['kaynak']} → {belgeler.anilan_adi(d['hedef'])}"
                         for d in dusenler),
            icon=":material/info:",
        )

    # DIKKAT: bu degiskenin adi "cevap" OLAMAZ -- src/cevap.py o adla import
    # edildi. eval/03 bu yuzden cokmustu (12 Eylul).
    llm, adres, model_adi = llm_baglantisi()
    mesaj = cevap.kullanici_mesaji(sonuclar, soru)

    with st.spinner("Yapay zekâ cevabı yazıyor..."):
        cevap_metni, hata, giden, gelen = cevap_uret(llm, model_adi, mesaj)

    if hata:
        st.error(f"Yapay zekâya ulaşılamadı.\n\n{hata}")
    else:
        st.markdown(cevap_metni)
        st.caption(f"{model_adi} · {giden} giden, {gelen} gelen token")

        # ATIF KONTROLU -- PROGRAM yapar, modelin iyi niyetine birakilmaz.
        # Mimari karar 5: "Prompt = niyet, kod = kontrol."
        anilanlar = atif.anilan(cevap_metni)
        kaynak_kumesi = {belgeler.kimlik(s["kayit"]) for s in sonuclar}
        dusen_kumesi = {d["hedef"] for d in dusenler}

        with st.container(border=True):
            st.markdown("**Atıf kontrolü** — cevapta anılan her madde numarası denetlendi")
            if not anilanlar:
                st.caption("Cevapta hiçbir madde numarası anılmamış.")
            for anilan in sorted(anilanlar, key=lambda x: (x[0] or "", x[1], x[2])):
                ad = belgeler.anilan_adi(anilan)
                durum, eslesenler = belgeler.cozumle(anilan, kaynak_kumesi)
                if durum == "dogru":
                    st.badge(f"{ad} — kaynaklar arasında",
                             color="green", icon=":material/check:")
                elif durum == "tek_eslesme":
                    st.badge(f"{ad} — belge adı yazılmamış, tek eşleşme: "
                             f"{belgeler.anilan_adi(eslesenler[0])}",
                             color="orange", icon=":material/help:")
                elif durum == "belirsiz":
                    st.badge(f"{ad} — hangi belge olduğu belirsiz, "
                             f"{len(eslesenler)} kaynak uyuyor",
                             color="orange", icon=":material/help:")
                elif belgeler.dusende_var_mi(anilan, dusen_kumesi):
                    # KIRMIZI DEGIL. Madde kaynaklarda yok ama bunun sebebi
                    # modelin uydurmasi DEGIL: atif siniri onu dusurdu, yani
                    # eksiklik BIZDE. Ikisini ayni renkle gostermek modeli
                    # haksiz suclamak olur -- projedeki "uydurma atif" ->
                    # "dogrulanamayan atif" ayriminin aynisi.
                    st.badge(f"{ad} — atıf sınırı nedeniyle gönderilmedi, "
                             f"denetlenemedi",
                             color="orange", icon=":material/info:")
                else:
                    st.badge(f"{ad} — kaynaklarda YOK",
                             color="red", icon=":material/error:")

    st.divider()
    st.subheader(f"Kaynaklar ({len(sonuclar)})")

    for s in sonuclar:
        kayit = s["kayit"]
        with st.container(border=True):
            st.markdown(f"**{kayit['kaynak']}** — {kayit['madde_basligi']}")
            if kayit["mulga"]:
                st.badge("yürürlükten kaldırılmış", color="red",
                         icon=":material/block:")
            st.caption(f"{s['nereden']} · anlam benzerligi {s['anlam_skoru']:.3f}")
            with st.expander("tam metni oku"):
                st.write(kayit["metin"])