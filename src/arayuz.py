import streamlit as st
import arama
import cevap
import atif
import belgeler

st.title("Anayasa Asistanı")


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
st.caption(f"{len(motor['kayitlar'])} madde yuklu")

soru = st.text_input("Sorunuz:")

if soru:
    sonuclar = arama.ara(motor, soru)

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