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
    "💎 <b>Добро пожаловать в «Хранитель Кристаллов»!</b>\n\n"
    "⛏️ <b>Добывай ману:</b> тапай по кристаллу, лови криты и нанимай магических помощников.\n"
    "🗺️ <b>Исследуй 5 глубин:</b> истощай Кристальные пещеры, Ледяные гроты и Огненные недра, чтобы добраться до Астральной бездны.\n"
    "✨ <b>Перерождайся:</b> собирай Осколки Вечности (+20% к добыче за каждый), качай постоянные Реликвии и штурмуй <b>Топ-10</b>!\n\n"
    "👇 <i>Нажми кнопку ниже, чтобы войти в игру:</i>"
)

HELP_TEXT = (
    "📖 <b>Как играть в «Хранитель Кристаллов»</b>\n\n"
    "1️⃣ <b>Мана и улучшения:</b> жми на кристалл для ручной добычи (шанс крита x5–x10) и покупай помощников в «Лавке» для пассивного дохода даже офлайн.\n"
    "2️⃣ <b>Истощение шахт:</b> каждая из 5 глубин имеет ограниченный запас. Когда шахта истощена на <b>75%</b> — открывается следующая, более прибыльная локация.\n"
    "3️⃣ <b>Вечность и Реликвии:</b> дойдя до Огненных недр, совершай Перерождение ради <b>Осколков Вечности (✨)</b>. Они не сгорают и усиливают всю добычу навсегда.\n"
    "4️⃣ <b>Бонусы:</b> заходи каждый день за серией наград (🔥), лови бонусные сундуки (🎁) и приглашай друзей за +2 500 маны."
)


def build_webapp_url(start_param=""):
    url = WEBAPP_URL
    if start_param:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}tgWebAppStartParam={start_param}"
    return url


def build_main_keyboard(start_param=""):
    return {
        "inline_keyboard": [
            [{"text": "💎 Играть в Хранитель Кристаллов", "web_app": {"url": build_webapp_url(start_param)}}],
            [{"text": "📖 Как играть", "callback_data": "show_help"}],
        ]
    }


def send_message(chat_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        requests.post(f"{API_URL}/sendMessage", json=payload, timeout=10)
    except requests.RequestException:
        pass  # best-effort: a dropped message shouldn't crash the webhook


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

    if "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb.get("id")
        chat = cb.get("message", {}).get("chat")
        if cb.get("data") == "show_help" and chat:
            try:
                requests.post(f"{API_URL}/answerCallbackQuery", json={"callback_query_id": cb_id}, timeout=5)
            except requests.RequestException:
                pass
            send_message(
                chat["id"],
                HELP_TEXT,
                reply_markup={
                    "inline_keyboard": [[
                        {"text": "💎 Начать добычу", "web_app": {"url": WEBAPP_URL}}
                    ]]
                },
            )
        return "ok", 200

    message = update.get("message") or update.get("edited_message") or {}
    text = (message.get("text") or "").strip()
    chat = message.get("chat")

    if not chat:
        return "ok", 200

    if text.startswith("/help"):
        send_message(chat["id"], HELP_TEXT, reply_markup=build_main_keyboard())
    elif text.startswith("/start"):
        parts = text.split(maxsplit=1)
        ref_param = parts[1] if len(parts) > 1 else ""
        send_message(chat["id"], WELCOME_TEXT, reply_markup=build_main_keyboard(ref_param))
    else:
        send_message(
            chat["id"],
            "Нажми кнопку ниже, чтобы вернуться к кристаллу 👇",
            reply_markup=build_main_keyboard(),
        )

    return "ok", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
