import streamlit as st
import requests
import pandas as pd
from datetime import datetime
import json

# ==========================================
# AYARLAR & SABİTLER
# ==========================================
SUPABASE_URL = "https://wvslxjblzlgblzzecefv.supabase.co/rest/v1/islemler"
SUPABASE_KEY = "sb_publishable_4dl1MHicNtVjFbZDNnbWzA_xQjK5B8G"
HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation"
}

TELEGRAM_BOT_TOKEN = "8742169604:AAGFt2VkKrdWRxhz_1OeIO-nbKubctSLCIw"
TELEGRAM_CHAT_ID = "-1003241078320"

st.set_page_config(page_title="Karmalgoritma Mobil", page_icon="🚀", layout="centered")

# --- WEB HİSSİNİ YOK ET (TAM EKRAN UYGULAMA MODU) ---
hide_streamlit_style = """
            <style>
            #MainMenu {visibility: hidden;}
            footer {visibility: hidden;}
            header {visibility: hidden;}
            .block-container {padding-top: 1rem; padding-bottom: 0rem;}
            </style>
            """
st.markdown(hide_streamlit_style, unsafe_allow_html=True)

# ==========================================
# FONKSİYONLAR
# ==========================================
@st.cache_data(ttl=5)
def get_okx_prices():
    try:
        res = requests.get("https://www.okx.com/api/v5/market/tickers?instType=SWAP", timeout=5)
        data = res.json().get("data", [])
        prices = {}
        for item in data:
            instId = item.get("instId", "")
            if "-USDT-SWAP" in instId:
                prices[instId.replace("-USDT-SWAP", "")] = float(item.get("last", 0))
        return prices
    except:
        return {}

def fetch_trades(piyasa):
    try:
        res = requests.get(f"{SUPABASE_URL}?piyasa=eq.{piyasa}&order=acilis_zamani.desc", headers=HEADERS)
        if res.status_code == 200: return res.json()
        return []
    except:
        return []

def send_telegram(mesaj):
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage", 
            data={"chat_id": TELEGRAM_CHAT_ID, "text": mesaj, "parse_mode": "HTML"},
            timeout=5
        )
    except Exception as e:
        st.toast(f"Telegram hatası: {e}")

def db_request(method, url, payload=None):
    try:
        if method == "POST":
            res = requests.post(url, headers=HEADERS, data=json.dumps(payload))
        elif method == "PATCH":
            res = requests.patch(url, headers=HEADERS, data=json.dumps(payload))
        res.raise_for_status()
        return True
    except Exception as e:
        st.error(f"Veritabanı Hatası: {e}")
        return False

def format_date(iso_str):
    if not iso_str: return "-"
    if len(iso_str) > 15:
        return f"{iso_str[8:10]}-{iso_str[5:7]} {iso_str[11:16]}"
    return iso_str

# ==========================================
# MOBİL ARAYÜZ
# ==========================================
st.title("🚀 Karmalgoritma")

# Canlı Fiyatlar
okx_prices = get_okx_prices()

# Üst Menü
secili_piyasa = st.selectbox("Piyasa Seçin", ["FUTURE", "FOREX", "VİOP", "BIST"])

# --- İŞLEM YÖNETİMİ BÖLÜMÜ (MOBİL UYUMLU FORMLAR) ---
st.markdown("### ⚙️ İşlem Yönetimi")

# 1. YENİ İŞLEM AÇ
with st.expander("➕ Yeni İşlem Aç", expanded=False):
    with st.form("yeni_islem_form"):
        col1, col2 = st.columns(2)
        sembol_input = col1.text_input("Sembol (Örn: BTC)").upper()
        
        # OKX Anlık Fiyat Gösterimi
        if secili_piyasa == "FUTURE" and sembol_input in okx_prices:
            st.caption(f"🟢 Canlı Fiyat: {okx_prices[sembol_input]}")
            
        giris_input = col2.number_input("Giriş Fiyatı", format="%.5f", step=0.00001)
        
        col3, col4 = st.columns(2)
        tp_input = col3.number_input("TP (Hedef)", format="%.5f", step=0.00001)
        sl_input = col4.number_input("SL (Stop)", format="%.5f", step=0.00001)
        
        if secili_piyasa == "FUTURE":
            kald_input = st.number_input("Kaldıraç (x)", value=20.0, step=1.0)
        else:
            kald_input = 1.0

        submit_yeni = st.form_submit_button("🚀 İşlemi Başlat ve Paylaş", use_container_width=True)
        
        if submit_yeni:
            if giris_input > 0 and sl_input > 0:
                yon = "LONG" if giris_input > sl_input else "SHORT"
                payload = {
                    "piyasa": secili_piyasa, "sembol": sembol_input, "yon": yon,
                    "giris_fiyati": giris_input, "tp": tp_input, "sl": sl_input,
                    "kaldirac": kald_input, "durum": "AÇIK", "acilis_zamani": datetime.now().isoformat()
                }
                if db_request("POST", SUPABASE_URL, payload):
                    tp_metin = f"<b>{tp_input}</b>" if tp_input > 0 else "Serbest"
                    msg = f"🚀 <b>YENİ İŞLEM ({secili_piyasa})</b>\n━━━━━━━━━━━━━━━━━━━━\n💎 Sembol: #{sembol_input}\n🎯 Yön: <b>{yon}</b>\n📥 Giriş: <b>{giris_input}</b>\n💰 Hedef: {tp_metin}\n🛡️ Stop: <b>{sl_input}</b>\n━━━━━━━━━━━━━━━━━━━━"
                    send_telegram(msg)
                    st.success("İşlem başarıyla açıldı!")
                    st.rerun()
            else:
                st.error("Lütfen geçerli fiyatlar girin.")

# Aktif İşlemleri Çek
data = fetch_trades(secili_piyasa)
acik_islemler_ham = [r for r in data if "KAPANDI" not in r.get("durum", "")]
kapali_islemler_ham = [r for r in data if "KAPANDI" in r.get("durum", "")]

# 2. AKTİF İŞLEMLERİ YÖNET
if acik_islemler_ham:
    with st.expander("🛠️ Açık İşlemi Yönet (Kapat / Güncelle)", expanded=False):
        islem_secenekleri = {f"{r['sembol']} ({r['yon']}) - Giriş: {r['giris_fiyati']}": r for r in acik_islemler_ham}
        secilen_islem_adi = st.selectbox("Yönetilecek İşlemi Seçin", list(islem_secenekleri.keys()))
        secilen_islem = islem_secenekleri[secilen_islem_adi]
        islem_id = secilen_islem["id"]
        
        tab_kapat, tab_guncelle = st.tabs(["⛔ Kapat", "🔄 TP/SL Güncelle"])
        
        with tab_kapat:
            with st.form("kapat_form"):
                kapanis_fiyat = st.number_input("Kapanış Fiyatını Girin", format="%.5f", step=0.00001)
                submit_kapat = st.form_submit_button("⛔ İşlemi Kapat ve Paylaş", use_container_width=True)
                
                if submit_kapat and kapanis_fiyat > 0:
                    giris = float(secilen_islem["giris_fiyati"])
                    if secilen_islem["yon"] == "LONG": pnl = ((kapanis_fiyat - giris) / giris) * 100
                    else: pnl = ((giris - kapanis_fiyat) / giris) * 100
                    
                    durum_metni = f"KAPANDI (%{pnl:.2f})"
                    if db_request("PATCH", f"{SUPABASE_URL}?id=eq.{islem_id}", {"durum": durum_metni, "kapanis_zamani": datetime.now().isoformat()}):
                        sonuc_emoji = "✅ KÂR" if pnl > 0 else "❌ ZARAR"
                        msg = f"⛔ <b>İŞLEM KAPATILDI ({secili_piyasa})</b>\n━━━━━━━━━━━━━━━━━━━━\n💎 Sembol: #{secilen_islem['sembol']}\n📥 Giriş: <b>{giris}</b>\n📤 Çıkış: <b>{kapanis_fiyat}</b>\n📊 Sonuç: <b>{sonuc_emoji} (%{pnl:.2f})</b>\n━━━━━━━━━━━━━━━━━━━━"
                        send_telegram(msg)
                        st.success("İşlem kapatıldı!")
                        st.rerun()

        with tab_guncelle:
            with st.form("guncelle_form"):
                yeni_tp = st.number_input("Yeni TP", value=float(secilen_islem.get("tp", 0.0)), format="%.5f")
                yeni_sl = st.number_input("Yeni SL", value=float(secilen_islem.get("sl", 0.0)), format="%.5f")
                submit_guncelle = st.form_submit_button("🔄 Değerleri Güncelle ve Paylaş", use_container_width=True)
                
                if submit_guncelle:
                    if db_request("PATCH", f"{SUPABASE_URL}?id=eq.{islem_id}", {"tp": yeni_tp, "sl": yeni_sl}):
                        msg = f"🔄 <b>TP/SL GÜNCELLENDİ ({secili_piyasa})</b>\n━━━━━━━━━━━━━━━━━━━━\n💎 Sembol: #{secilen_islem['sembol']}\n🎯 Yön: <b>{secilen_islem['yon']}</b>\n💰 Yeni TP: <b>{yeni_tp}</b>\n🛡️ Yeni SL: <b>{yeni_sl}</b>\n━━━━━━━━━━━━━━━━━━━━"
                        send_telegram(msg)
                        st.success("Değerler güncellendi!")
                        st.rerun()

st.divider()

# --- PANO / TABLOLAR BÖLÜMÜ ---
@st.fragment(run_every=5)
def canli_tablolari_goster():
    # Canlı fiyatları ve veritabanını her 5 saniyede taze çek
    guncel_okx = get_okx_prices()
    guncel_data = fetch_trades(secili_piyasa)
    acik_islem_listesi = [r for r in guncel_data if "KAPANDI" not in r.get("durum", "")]
    kapali_islem_listesi = [r for r in guncel_data if "KAPANDI" in r.get("durum", "")]
    
    st.markdown(f"### 🟢 Aktif {secili_piyasa} İşlemleri")
    
    acik_tablo_verisi = []
    for r in acik_islem_listesi:
        durum = r.get("durum", "AÇIK")
        if secili_piyasa == "FUTURE":
            sembol_saf = r["sembol"].upper().replace("USDT", "")
            fiyat = guncel_okx.get(sembol_saf)
            giris = float(r["giris_fiyati"])
            if fiyat and giris > 0:
                kaldirac = float(r.get("kaldirac", 20.0))
                if r["yon"] == "LONG": roe = (((fiyat - giris) / giris) * 100) * kaldirac
                else: roe = (((giris - fiyat) / giris) * 100) * kaldirac
                
                durum = f"🟢 +%{roe:.2f}" if roe > 0 else f"🔴 %{roe:.2f}"
                if roe == 0: durum = "⚪ %0.00"

        acik_tablo_verisi.append({
            "Sembol": f"{r['sembol']} ({r['yon']})",
            "Giriş": r["giris_fiyati"],
            "Durum/PnL": durum,
            "TP / SL": f"{r.get('tp', 0)} / {r.get('sl', 0)}"
        })

    if acik_tablo_verisi:
        st.dataframe(pd.DataFrame(acik_tablo_verisi), use_container_width=True, hide_index=True)
    else:
        st.info("Açık işlem bulunmuyor.")

    st.markdown("### 📁 Kapanan İşlemler")
    kapali_tablo_verisi = []
    for r in kapali_islem_listesi[:10]:
        durum = r.get("durum", "")
        durum_emojili = f"🔴 {durum}" if "-" in durum else f"🟢 {durum}"
        kapali_tablo_verisi.append({
            "Sembol": f"{r['sembol']} ({r['yon']})",
            "Giriş": r["giris_fiyati"],
            "Sonuç": durum_emojili,
            "Tarih": format_date(r.get("kapanis_zamani"))
        })

    if kapali_tablo_verisi:
        st.dataframe(pd.DataFrame(kapali_tablo_verisi), use_container_width=True, hide_index=True)
    else:
        st.info("Kapanmış işlem bulunmuyor.")

# Otomatik yenilenen bloğu ekrana basıyoruz
canli_tablolari_goster()
