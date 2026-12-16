import os
import json
import logging
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://endj1.github.io/Crystal-miner/")
CHANNEL_URL = os.environ.get("CHANNEL_URL", "https://t.me/Crystal_miner7")

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

STARS_CATALOG = {
    "stars_shards_5": {
        "title": "Мешочек Осколков (+5 ✨)",
        "description": "Навсегда усиливает добычу на +100% и открывает Реликвии",
        "stars": 80,
        "shards": 5
    },
    "stars_shards_20": {
        "title": "Сундук Архимага (+20 ✨)",
        "description": "Запас Осколков Вечности для прокачки Зала Реликвий",
        "stars": 170,
        "shards": 20
    },
    "stars_shards_50": {
        "title": "Сокровищница Вечности (+50 ✨)",
        "description": "Максимальный набор с выгодой — взлёт в Топ-10 Хранителей",
        "stars": 260,
        "shards": 50
    },
    "stars_boost_5x": {
        "title": "Королевский Буст ×5 (30 мин)",
        "description": "Мгновенно умножает всю добычу в 5 раз на 30 минут",
        "stars": 90,
        "shards": 0
    }
}


def tg_post(method: str, payload: dict):
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN is not set!")
        return {"ok": False, "description": "BOT_TOKEN missing"}
    resp = requests.post(f"{TG_API}/{method}", json=payload, timeout=10)
    return resp.json()


@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "Crystal Miner Bot"}), 200


@app.route("/api/create-invoice", methods=["POST"])
def create_invoice():
    data = request.get_json(silent=True) or {}
    user_id = str(data.get("user_id", "")).strip()
    item_id = str(data.get("item_id", "")).strip()

    item = STARS_CATALOG.get(item_id)
    if not item:
        return jsonify({"error": "Unknown item_id"}), 400

    invoice_payload = json.dumps({
        "user_id": user_id,
        "item_id": item_id
    }, ensure_ascii=False)

    res = tg_post("createInvoiceLink", {
        "title": item["title"],
        "description": item["description"],
        "payload": invoice_payload,
        "provider_token": "",  # Для Telegram Stars (XTR) обязательно пустая строка
        "currency": "XTR",
        "prices": [
            {"label": item["title"], "amount": item["stars"]}
        ]
    })

    if not res.get("ok"):
        logger.error("createInvoiceLink failed: %s", res)
        return jsonify({"error": res.get("description", "Telegram API error")}), 500

    return jsonify({"invoice_link": res["result"]}), 200


@app.route("/webhook", methods=["POST"])
def telegram_webhook():
    update = request.get_json(silent=True) or {}

    # 1. Обязательное подтверждение платежа в Telegram Stars (до 10 сек)
    if "pre_checkout_query" in update:
        pcq = update["pre_checkout_query"]
        tg_post("answerPreCheckoutQuery", {
            "pre_checkout_query_id": pcq["id"],
            "ok": True
        })
        return jsonify({"ok": True}), 200

    # 2. Обработка сообщений и успешной оплаты
    message = update.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")

    if "successful_payment" in message and chat_id:
        sp = message["successful_payment"]
        total_stars = sp.get("total_amount", 0)
        try:
            meta = json.loads(sp.get("invoice_payload", "{}"))
        except Exception:
            meta = {}
        item = STARS_CATALOG.get(meta.get("item_id", ""), {})
        title = item.get("title", "Набор Хранителя")

        tg_post("sendMessage", {
            "chat_id": chat_id,
            "text": f"✨ Спасибо за покупку ({total_stars} ⭐)!
Награда «{title}» уже зачислена в игру.",
            "reply_markup": {
                "inline_keyboard": [[
                    {"text": "💎 Вернуться в игру", "web_app": {"url": WEBAPP_URL}}
                ]]
            }
        })
        return jsonify({"ok": True}), 200

    text = (message.get("text") or "").strip()
    if chat_id and text.startswith("/start"):
        parts = text.split(maxsplit=1)
        start_param = parts[1].strip() if len(parts) > 1 else ""
        launch_url = f"{WEBAPP_URL}?tgWebAppStartParam={start_param}" if start_param else WEBAPP_URL

        tg_post("sendMessage", {
            "chat_id": chat_id,
            "text": (
                "💎 Добро пожаловать в «Хранитель Кристаллов»!

"
                "⛏️ Тапай по кристаллу и открывай 5 магических глубин
"
                "🎡 Крути Колесо Фортуны каждые 6 часов
"
                "✨ Копи Осколки Вечности и покоряй Топ-10!"
            ),
            "reply_markup": {
                "inline_keyboard": [
                    [{"text": "🎮 Играть сейчас", "web_app": {"url": launch_url}}],
                    [{"text": "📢 Официальный канал", "url": CHANNEL_URL}]
                ]
            }
        })

    return jsonify({"ok": True}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
