import os
import time
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from tradingview_ta import TA_Handler, Interval

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
CHAT_ID = os.environ.get("CHAT_ID", "").strip()

KATILIM_HISSELERI = [
    "ASELS", "BIMAS", "TUPRS", "EREGL", "MPARK", "EKGYO", "ENERY", "ENJSA",
    "KRDMD", "AHGAZ", "AKCNS", "AKFYE", "ALBRK", "BERA", "BINHO", "GRSEL",
    "KATMR", "KCAER", "TCKRC", "ALTNY", "ARDYZ", "AYDEM", "BASGZ", "BIENY",
    "BUCIM", "CVKMD", "CWENE", "CIMSA", "DOFRB", "EGGUB", "EGPRO", "EKOS",
    "FORTE", "GUBRF", "GLRMK", "HATSN", "ISDMR", "KARSN", "KBORU", "LMKDC",
    "LOGO", "MAVI", "MEGMT", "MOGAN", "NATEN", "OBAMS", "ORGE", "PETKM",
    "SDTTR", "SELEC", "SMRTG", "TKFEN", "VAKKO", "YEOTK", "YIGIT"
]

OLUMLU_KELIMELER = [
    "sözleşme", "ihale", "sipariş", "anlaşma", "yatırım", "kapasite artışı",
    "temettü", "kâr payı", "bedelsiz", "geri alım", "pay alım", "teşvik",
    "ortaklık", "devralma", "satın alma", "rekor", "büyüme", "onay"
]

def tr_saati():
    return datetime.now(timezone(timedelta(hours=3)))

def seans_icinde_mi():
    simdi = tr_saati()
    if simdi.weekday() >= 5:
        return False
    dakika = simdi.hour * 60 + simdi.minute
    return 595 <= dakika <= 1090

def telegram_gonder(mesaj):
    if not TELEGRAM_TOKEN or not CHAT_ID:
        print("Telegram bilgileri eksik.")
        return
    tg_host = "api.telegram" + ".org"
    url = f"https://{tg_host}/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": mesaj,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    try:
        requests.post(url, json=payload, timeout=15)
    except Exception as e:
        print("Telegram gönderim hatası:", e)

def olumlu_haber_ara(sembol):
    bulunanlar = []
    try:
        sorgu = f"{sembol} KAP OR ihale OR sözleşme OR yatırım when:1h"
        news_host = "news.google" + ".com"
        url = f"https://{news_host}/rss/search?q={requests.utils.quote(sorgu)}&hl=tr&gl=TR&ceid=TR:tr"
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:5]:
                baslik = item.find("title").text or ""
                baslik_kucuk = baslik.lower()
                if sembol.lower() in baslik_kucuk and any(k in baslik_kucuk for k in OLUMLU_KELIMELER):
                    bulunanlar.append(baslik.split(" - ")[0])
    except Exception:
        pass
    return bulunanlar[:2]

def tarama_yap():
    if not seans_icinde_mi():
        print("Seans dışındayız (09:55 - 18:10). Sadece seans içi bildirim gönderilir.")
        return

    bildirimler = []

    for sembol in KATILIM_HISSELERI:
        try:
            h15 = TA_Handler(
                symbol=sembol,
                screener="turkey",
                exchange="BIST",
                interval=Interval.INTERVAL_15_MINUTES
            )
            a15 = h15.get_analysis()
            ozet_15 = a15.summary.get("RECOMMENDATION", "")
            rsi_15 = a15.indicators.get("RSI", 0)
            fiyat = a15.indicators.get("close", 0)

            h1 = TA_Handler(
                symbol=sembol,
                screener="turkey",
                exchange="BIST",
                interval=Interval.INTERVAL_1_HOUR
            )
            a1 = h1.get_analysis()
            ozet_1 = a1.summary.get("RECOMMENDATION", "")
            rsi_1 = a1.indicators.get("RSI", 0)

            teknik_onay = (ozet_15 in ["STRONG_BUY", "BUY"]) and (ozet_1 in ["STRONG_BUY", "BUY"])
            haberler = olumlu_haber_ara(sembol)

            if (teknik_onay and haberler) or (ozet_15 == "STRONG_BUY" and ozet_1 == "STRONG_BUY"):
                mesaj_satir = (
                    f"🟢 <b>#{sembol}</b> | Fiyat: <b>{fiyat:.2f} TL</b>\n"
                    f"   • 15dk Grafik: <b>{ozet_15}</b> (RSI: {rsi_15:.1f})\n"
                    f"   • 1sa Grafik: <b>{ozet_1}</b> (RSI: {rsi_1:.1f})"
                )
                if haberler:
                    mesaj_satir += "\n   • 📰 <b>Olumlu Haber/KAP:</b> " + " | ".join(haberler)
                bildirimler.append(mesaj_satir)

            time.sleep(0.4)
        except Exception as e:
            print(f"{sembol} atlandı:", e)

    if bildirimler:
        baslik = f"🚀 <b>BIST KATILIM SEANS İÇİ SİNYAL ({tr_saati().strftime('%H:%M')})</b>\n\n"
        telegram_gonder(baslik + "\n\n".join(bildirimler))
    else:
        print("Şu an kriterlere uyan seans içi sinyal/haber yok.")

if __name__ == "__main__":
    tarama_yap()
