import os
import requests
from flask import Flask, request

app = Flask(__name__)

# These three values are set as Environment Variables in the Render dashboard,
# not hardcoded here, so they never end up in your GitHub repo.
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "https://endj1.github.io/Crystal-miner/")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")

API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

WELCOME_TEXT = (
    "\u2728 Добро пожаловать в «Хранитель Кристаллов»!\n\n"
    "Добывай ману, качай магических помощников и собирай бонусы. "
    "Приглашай друзей — получите бонус вместе!\n\n"
    "Нажми кнопку ниже, чтобы начать \U0001F447"
)


def send_welcome(chat_id):
    payload = {
        "chat_id": chat_id,
        "text": WELCOME_TEXT,
        "reply_markup": {
            "inline_keyboard": [[
                {"text": "\U0001F48E Играть", "web_app": {"url": WEBAPP_URL}}
            ]]
        },
    }
    try:
        requests.post(f"{API_URL}/sendMessage", json=payload, timeout=10)
    except requests.RequestException:
        pass  # best-effort: a dropped welcome message shouldn't crash the webhook


@app.get("/")
def health():
    # Render pings this so it knows the service is alive; also handy for a manual check.
    return "Crystal Miner bot is running", 200


@app.post("/webhook")
def webhook():
    # Telegram echoes back the secret_token we registered with setWebhook, in this header.
    # Without this check, anyone who finds the URL could send fake "updates" to your bot.
    if WEBHOOK_SECRET:
        incoming = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if incoming != WEBHOOK_SECRET:
            return "forbidden", 403

    update = request.get_json(silent=True) or {}
    message = update.get("message") or update.get("edited_message") or {}
    text = message.get("text", "")
    chat = message.get("chat")

    if chat and text.startswith("/start"):
        send_welcome(chat["id"])

    return "ok", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
