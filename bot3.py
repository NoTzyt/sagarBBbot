import yfinance as yf
import pandas as pd
import requests
import time
import matplotlib.pyplot as plt
from datetime import datetime
import os

# ---------- TELEGRAM CONFIG ----------
BOT_TOKEN = "8059241099:AAGwaX4titSEkOUXn4Zqgr3KDtECTno38tE"

def send_text(chat_id, message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML"
    }
    requests.post(url, data=payload)

def send_photo(chat_id, photo_path, caption):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    with open(photo_path, "rb") as photo:
        payload = {
            "chat_id": chat_id,
            "caption": caption,
            "parse_mode": "HTML"
        }
        requests.post(url, data=payload, files={"photo": photo})

# ---------- ANALYSIS ----------
def analyze_stock(stock):
    try:
        data = yf.download(
            stock,
            interval="1d",
            period="6mo",
            progress=False,
            auto_adjust=True
        )

        if data.empty:
            return None, "❌ No data found (check symbol)", None

        # 🔒 Force single-level columns
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        close = data["Close"]

        data["EMA9"] = close.ewm(span=9, adjust=False).mean()
        data["EMA21"] = close.ewm(span=21, adjust=False).mean()

        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        rs = gain.rolling(14).mean() / loss.rolling(14).mean()
        data["RSI"] = 100 - (100 / (1 + rs))
        high = data["High"]
        low = data["Low"]
        close = data["Close"]

        tr = pd.concat([
        high - low,
            (high - close.shift()).abs(),
            (low - close.shift()).abs()
        ], axis=1).max(axis=1)

        data["ATR"] = tr.rolling(14).mean()


        data = data.dropna()
        if data.empty:
            return None, "⚠️ Indicators not ready", None

        latest = data.iloc[-1]

        ema9 = latest["EMA9"].item()
        ema21 = latest["EMA21"].item()
        rsi = latest["RSI"].item()
        price = latest["Close"].item()
        atr = latest["ATR"].item()


        sl = target = None

        if ema9 > ema21 and rsi > 45:
            signal = "🟢 BUY"
            sl = round(price - atr, 2)
            target = round(price + (2 * atr), 2)

        elif ema9 < ema21 and rsi < 50:
            signal = "🔴 SELL"
            sl = round(price + atr, 2)
            target = round(price - (2 * atr), 2)

        else:
            signal = "⚪ NO TRADE"


        return data, signal, round(price, 2), sl, target

    except Exception as e:
        return None, f"❌ Error: {e}", None


# ---------- CHART ----------
def create_chart(data, stock):
    plt.figure(figsize=(6,4))
    plt.plot(data["Close"], label="Price")
    plt.plot(data["EMA9"], label="EMA 9")
    plt.plot(data["EMA21"], label="EMA 21")
    plt.legend()
    plt.title(stock)
    plt.grid()

    filename = f"{stock}.png"
    plt.savefig(filename)
    plt.close()
    return filename

# ---------- BOT LOOP ----------
print("📊 Interactive Telegram Stock Bot Started")

last_update_id = None

while True:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
    if last_update_id:
        url += f"?offset={last_update_id + 1}"

    updates = requests.get(url).json()

    for update in updates.get("result", []):
        last_update_id = update["update_id"]
        chat_id = update["message"]["chat"]["id"]
        text = update["message"].get("text", "").upper()

        if not text:
            continue

        stock = text if text.endswith(".NS") else text + ".NS"

        data, signal, price, sl, target = analyze_stock(stock)


        if data is None:
            send_text(chat_id, signal)
            continue

        chart = create_chart(data, stock)

        caption = (
            f"<b>{stock}</b>\n"
            f"📅 Timeframe: DAILY (Swing)\n"
            f"💰 Price: ₹{price}\n"
            f"📊 Signal: {signal}\n"
        )

        if sl and target:
            caption += f"🛑 SL: ₹{sl}\n🎯 Target: ₹{target}\n"

        caption += f"🕒 {datetime.now().strftime('%d %b %Y %H:%M')}"


        send_photo(chat_id, chart, caption)
        os.remove(chart)

    time.sleep(1)
