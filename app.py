import os
import json
import time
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
CHANNEL_USERNAME = os.environ.get("CHANNEL_USERNAME", "@Crystal_miner7")

FIREBASE_DB_URL = "https://crystal-miner-8f1d6-default-rtdb.europe-west1.firebasedatabase.app"
FIREBASE_DB_SECRET = os.environ.get("FIREBASE_DB_SECRET", "")

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

STARS_CATALOG = {
    "stars_shards_5": {
        "title": "Мешочек Усиления (×2 на 24ч)",
        "description": "Удваивает всю добычу (+100%) на 24 часа",
        "stars": 80,
        "shards": 0
    },
    "stars_shards_20": {
        "title": "Сундук Архимага (+20 ✨)",
        "description": "Запас Осколков Вечности для прокачки Зала Реликвий",
        "stars": 170,
        "shards": 20
    },
    "stars_shards_50": {
        "title": "Сокровищница Вечности (+50 ✨)",
        "description": "Максимальный набор с выгодой — взлёт в Рейтинг Хранителей",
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

RAID_BOSSES = [
    {"level": 1, "name": "Обсидиановый голем", "maxHp": 500000, "ash": 2, "ice": 1, "mana": 25000},
    {"level": 2, "name": "Ледяной титан", "maxHp": 1500000, "ash": 3, "ice": 2, "mana": 50000},
    {"level": 3, "name": "Пожиратель недр", "maxHp": 5000000, "ash": 4, "ice": 3, "mana": 100000},
]

RAID_DURATION_SEC = 24 * 60 * 60  # 24 часа на босса


def tg_post(method: str, payload: dict):
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN is not set!")
        return {"ok": False, "description": "BOT_TOKEN missing"}
    resp = requests.post(f"{TG_API}/{method}", json=payload, timeout=10)
    return resp.json()


def record_stars_payment(user_id: str, username: str, first_name: str, amount: int, item_id: str, charge_id: str):
    """Записывает подтверждённую оплату Stars в Firebase (/payments и /players/{id}/starsSpent)."""
    if not FIREBASE_DB_SECRET:
        logger.error("FIREBASE_DB_SECRET is not set — payment not saved to Firebase!")
        return

    auth = {"auth": FIREBASE_DB_SECRET}
    now_ms = int(time.time() * 1000)

    try:
        payment_url = f"{FIREBASE_DB_URL}/payments/{charge_id}.json"
        existing = requests.get(payment_url, params=auth, timeout=10)
        if existing.status_code == 200 and existing.json() is not None:
            logger.info("Payment %s already recorded, skipping.", charge_id)
            return

        payment_data = {
            "userId": str(user_id),
            "name": first_name or "",
            "username": username or "",
            "stars": int(amount),
            "item": item_id,
            "createdAt": now_ms,
        }
        requests.put(payment_url, params=auth, json=payment_data, timeout=10)

        spent_url = f"{FIREBASE_DB_URL}/players/{user_id}/starsSpent.json"
        resp = requests.get(spent_url, params=auth, timeout=10)
        current_spent = resp.json() if resp.status_code == 200 and isinstance(resp.json(), (int, float)) else 0
        new_total = int(current_spent) + int(amount)
        requests.put(spent_url, params=auth, json=new_total, timeout=10)

        logger.info("Recorded Stars payment: user=%s, amount=%s, total=%s", user_id, amount, new_total)
    except Exception as e:
        logger.exception("Failed to record Stars payment in Firebase: %s", e)


def get_or_create_raid():
    """Читает текущего рейд-босса из Firebase или создаёт нового."""
    auth = {"auth": FIREBASE_DB_SECRET}
    raid_url = f"{FIREBASE_DB_URL}/raid/current.json"
    resp = requests.get(raid_url, params=auth, timeout=10)
    raid = resp.json() if resp.status_code == 200 else None
    now = int(time.time())

    if not raid or not isinstance(raid, dict) or now >= int(raid.get("endsAt", 0)):
        prev_level = int(raid.get("level", 0)) if isinstance(raid, dict) else 0
        next_level = (prev_level % len(RAID_BOSSES)) + 1
        template = RAID_BOSSES[next_level - 1]
        raid = {
            "id": f"boss_{now}",
            "level": template["level"],
            "name": template["name"],
            "maxHp": template["maxHp"],
            "hp": template["maxHp"],
            "rewardAsh": template["ash"],
            "rewardIce": template["ice"],
            "rewardMana": template["mana"],
            "endsAt": now + RAID_DURATION_SEC,
            "defeated": False,
            "damage": {},
            "claimed": {},
        }
        requests.put(raid_url, params=auth, json=raid, timeout=10)

    return raid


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
        "provider_token": "",
        "currency": "XTR",
        "prices": [
            {"label": item["title"], "amount": item["stars"]}
        ]
    })

    if not res.get("ok"):
        logger.error("createInvoiceLink failed: %s", res)
        return jsonify({"error": res.get("description", "Telegram API error")}), 500

    return jsonify({"invoice_link": res["result"]}), 200


@app.route("/api/redeem-promo", methods=["POST"])
def redeem_promo():
    if not FIREBASE_DB_SECRET:
        return jsonify({"error": "Сервер промокодов не настроен"}), 500

    data = request.get_json(silent=True) or {}
    user_id = str(data.get("user_id", "")).strip()
    code = str(data.get("code", "")).strip().upper()

    if not user_id or not code:
        return jsonify({"error": "Введите промокод"}), 400
    if not all(c.isalnum() or c in "_-" for c in code) or len(code) > 32:
        return jsonify({"error": "Некорректный формат кода"}), 400

    auth = {"auth": FIREBASE_DB_SECRET}
    promo_url = f"{FIREBASE_DB_URL}/promos/{code}.json"

    try:
        resp = requests.get(promo_url, params=auth, timeout=10)
        promo = resp.json() if resp.status_code == 200 else None

        if not promo or not isinstance(promo, dict):
            return jsonify({"error": "Промокод не найден"}), 404
        if not promo.get("active", True):
            return jsonify({"error": "Промокод уже недействителен"}), 400

        used_by = promo.get("usedBy") or {}
        if user_id in used_by:
            return jsonify({"error": "Ты уже активировал этот промокод"}), 400

        max_uses = int(promo.get("maxUses") or 0)
        used_count = int(promo.get("usedCount") or 0)
        if max_uses > 0 and used_count >= max_uses:
            return jsonify({"error": "Лимит активаций исчерпан"}), 400

        now_ms = int(time.time() * 1000)
        expires_at = promo.get("expiresAt")
        if expires_at and now_ms > int(expires_at):
            return jsonify({"error": "Срок действия промокода истёк"}), 400

        requests.put(
            f"{FIREBASE_DB_URL}/promos/{code}/usedBy/{user_id}.json",
            params=auth, json=now_ms, timeout=10
        )
        requests.put(
            f"{FIREBASE_DB_URL}/promos/{code}/usedCount.json",
            params=auth, json=used_count + 1, timeout=10
        )

        reward_type = promo.get("rewardType", "shards")
        reward = {"type": reward_type}
        if reward_type == "boost":
            reward["mul"] = int(promo.get("mul", 2))
            reward["sec"] = int(promo.get("sec", 1800))
        else:
            reward["amount"] = int(promo.get("amount", 1))

        return jsonify({"ok": True, "reward": reward}), 200
    except Exception as e:
        logger.exception("Promo redeem error: %s", e)
        return jsonify({"error": "Ошибка сервера, попробуйте позже"}), 500


@app.route("/api/check-subscription", methods=["POST"])
def check_subscription():
    data = request.get_json(silent=True) or {}
    user_id = str(data.get("user_id", "")).strip()
    if not user_id or not user_id.isdigit():
        return jsonify({"subscribed": False, "error": "Неверный user_id"}), 400

    res = tg_post("getChatMember", {
        "chat_id": CHANNEL_USERNAME,
        "user_id": int(user_id)
    })

    if not res.get("ok"):
        logger.warning("getChatMember failed for %s: %s", user_id, res)
        return jsonify({"subscribed": False, "error": "Не удалось проверить подписку"}), 502

    status = (res.get("result") or {}).get("status", "")
    is_subscribed = status in ("member", "administrator", "creator")
    return jsonify({"subscribed": is_subscribed, "status": status}), 200


@app.route("/api/raid/status", methods=["GET"])
def raid_status():
    if not FIREBASE_DB_SECRET:
        return jsonify({"ok": False, "error": "Сервер не настроен"}), 500

    uid = str(request.args.get("uid", "")).strip()
    try:
        raid = get_or_create_raid()
        dmg_map = raid.get("damage") or {}
        leaderboard = sorted(
            [
                {"uid": k, "name": v.get("name", f"Игрок {k[-4:]}"), "damage": v.get("total", 0)}
                for k, v in dmg_map.items()
                if isinstance(v, dict)
            ],
            key=lambda x: x["damage"],
            reverse=True,
        )

        my_dmg = dmg_map.get(uid, {}).get("total", 0) if uid and isinstance(dmg_map.get(uid), dict) else 0
        claimed = bool((raid.get("claimed") or {}).get(uid)) if uid else False

        return jsonify({
            "ok": True,
            "id": raid["id"],
            "level": raid["level"],
            "name": raid["name"],
            "maxHp": raid["maxHp"],
            "hp": raid["hp"],
            "endsAt": raid["endsAt"],
            "defeated": raid.get("defeated", False),
            "myDamage": my_dmg,
            "claimed": claimed,
            "rewardAsh": raid["rewardAsh"],
            "rewardIce": raid["rewardIce"],
            "rewardMana": raid["rewardMana"],
            "leaderboard": leaderboard[:10],
        }), 200
    except Exception as e:
        logger.exception("Raid status error: %s", e)
        return jsonify({"ok": False, "error": "Ошибка загрузки рейда"}), 500


@app.route("/api/raid/hit", methods=["POST"])
def raid_hit():
    if not FIREBASE_DB_SECRET:
        return jsonify({"ok": False, "error": "Сервер не настроен"}), 500

    data = request.get_json(silent=True) or {}
    uid = str(data.get("uid", "")).strip()
    username = str(data.get("name", "Хранитель"))[:24]
    try:
        damage = int(data.get("damage", 0))
    except (TypeError, ValueError):
        damage = 0

    if not uid or damage <= 0:
        return jsonify({"ok": False, "error": "Некорректные данные"}), 400

    # Ограничение урона за одну 30-секундную попытку
    damage = min(damage, 250000)

    try:
        auth = {"auth": FIREBASE_DB_SECRET}
        raid = get_or_create_raid()
        if raid.get("defeated"):
            return jsonify({"ok": False, "error": "Босс уже повержен!"}), 400

        new_hp = max(0, int(raid["hp"]) - damage)
        defeated = new_hp == 0

        dmg_url = f"{FIREBASE_DB_URL}/raid/current/damage/{uid}.json"
        prev_resp = requests.get(dmg_url, params=auth, timeout=10)
        prev = prev_resp.json() if prev_resp.status_code == 200 and isinstance(prev_resp.json(), dict) else {}
        new_total = int(prev.get("total", 0)) + damage

        requests.put(dmg_url, params=auth, json={"name": username, "total": new_total}, timeout=10)
        requests.patch(
            f"{FIREBASE_DB_URL}/raid/current.json",
            params=auth,
            json={"hp": new_hp, "defeated": defeated},
            timeout=10,
        )

        return jsonify({
            "ok": True,
            "hp": new_hp,
            "maxHp": raid["maxHp"],
            "defeated": defeated,
            "myDamage": new_total,
        }), 200
    except Exception as e:
        logger.exception("Raid hit error: %s", e)
        return jsonify({"ok": False, "error": "Ошибка сохранения урона"}), 500


@app.route("/api/raid/claim", methods=["POST"])
def raid_claim():
    if not FIREBASE_DB_SECRET:
        return jsonify({"ok": False, "error": "Сервер не настроен"}), 500

    data = request.get_json(silent=True) or {}
    uid = str(data.get("uid", "")).strip()
    if not uid:
        return jsonify({"ok": False, "error": "Нет uid"}), 400

    try:
        auth = {"auth": FIREBASE_DB_SECRET}
        raid = get_or_create_raid()
        if not raid.get("defeated"):
            return jsonify({"ok": False, "error": "Босс ещё жив"}), 400

        dmg_map = raid.get("damage") or {}
        if uid not in dmg_map:
            return jsonify({"ok": False, "error": "Ты не участвовал в бою"}), 400

        claimed_map = raid.get("claimed") or {}
        if claimed_map.get(uid):
            return jsonify({"ok": False, "error": "Награда уже получена"}), 400

        sorted_uids = sorted(
            [k for k, v in dmg_map.items() if isinstance(v, dict)],
            key=lambda k: dmg_map[k].get("total", 0),
            reverse=True,
        )
        rank = sorted_uids.index(uid) + 1
        bonus_shards = 3 if rank == 1 else (2 if rank == 2 else (1 if rank == 3 else 0))

        requests.put(
            f"{FIREBASE_DB_URL}/raid/current/claimed/{uid}.json",
            params=auth,
            json=True,
            timeout=10,
        )

        return jsonify({
            "ok": True,
            "rank": rank,
            "rewardMana": raid["rewardMana"],
            "rewardAsh": raid["rewardAsh"],
            "rewardIce": raid["rewardIce"],
            "rewardShards": bonus_shards,
        }), 200
    except Exception as e:
        logger.exception("Raid claim error: %s", e)
        return jsonify({"ok": False, "error": "Ошибка выдачи награды"}), 500


@app.route("/webhook", methods=["POST"])
def telegram_webhook():
    update = request.get_json(silent=True) or {}

    if "pre_checkout_query" in update:
        pcq = update["pre_checkout_query"]
        tg_post("answerPreCheckoutQuery", {
            "pre_checkout_query_id": pcq["id"],
            "ok": True
        })
        return jsonify({"ok": True}), 200

    message = update.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")

    if "successful_payment" in message and chat_id:
        sp = message["successful_payment"]
        total_stars = sp.get("total_amount", 0)
        charge_id = sp.get("telegram_payment_charge_id") or str(int(time.time() * 1000))
        try:
            meta = json.loads(sp.get("invoice_payload", "{}"))
        except Exception:
            meta = {}

        item_id = meta.get("item_id", "")
        item = STARS_CATALOG.get(item_id, {})
        title = item.get("title", "Набор Хранителя")

        sender = message.get("from") or {}
        player_id = str(meta.get("user_id") or sender.get("id") or chat_id)
        record_stars_payment(
            user_id=player_id,
            username=sender.get("username", ""),
            first_name=sender.get("first_name", "Игрок"),
            amount=total_stars,
            item_id=item_id,
            charge_id=charge_id,
        )

        msg_text = (
            f"✨ Спасибо за покупку ({total_stars} ⭐)!\n"
            f"Награда «{title}» уже зачислена в игру."
        )
        tg_post("sendMessage", {
            "chat_id": chat_id,
            "text": msg_text,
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

        welcome_text = (
            "💎 Добро пожаловать в «Хранитель Кристаллов»!\n\n"
            "⛏️ Тапай по кристаллу и открывай 5 магических глубин\n"
            "🎡 Крути Колесо Фортуны каждые 6 часов\n"
            "✨ Копи Осколки Вечности и покоряй Рейтинг!"
        )
        tg_post("sendMessage", {
            "chat_id": chat_id,
            "text": welcome_text,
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
