import os
import json
import time
import hmac
import hashlib
import logging
from urllib.parse import parse_qsl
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

# Список заблокированных Telegram ID
BANNED_UIDS = {
    "1214555803",  # Декабрь / Q
}

INIT_DATA_MAX_AGE_SEC = 24 * 60 * 60  # 24 часа

REFERRAL_TARGET = 10
REFERRAL_SHARDS = 15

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
RAID_HIT_COOLDOWN_SEC = 25        # Минимальная пауза между атаками


def is_valid_uid(uid: str) -> bool:
    return bool(uid) and len(uid) <= 64 and all(c.isalnum() or c in "_-" for c in uid)


def verify_telegram_init_data(init_data: str):
    """
    Проверяет HMAC-SHA256 подпись Telegram.WebApp.initData.
    Возвращает dict с пользователем {"id": "...", "name": "...", "username": "..."} или (None, error_msg).
    """
    if not BOT_TOKEN:
        return None, "BOT_TOKEN не настроен на сервере"
    if not init_data or not isinstance(init_data, str):
        return None, "Откройте игру через Telegram"

    try:
        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
    except Exception:
        return None, "Некорректные данные авторизации"

    received_hash = parsed.pop("hash", None)
    if not received_hash:
        return None, "Отсутствует подпись Telegram"

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        return None, "Неверная подпись Telegram"

    auth_date_str = parsed.get("auth_date", "0")
    try:
        auth_date = int(auth_date_str)
    except ValueError:
        return None, "Некорректный auth_date"

    if int(time.time()) - auth_date > INIT_DATA_MAX_AGE_SEC:
        return None, "Сессия устарела — перезапусти игру в Telegram"

    user_raw = parsed.get("user")
    if not user_raw:
        return None, "Нет данных пользователя"

    try:
        user_obj = json.loads(user_raw)
    except Exception:
        return None, "Ошибка чтения профиля"

    uid = str(user_obj.get("id", "")).strip()
    if not uid.isdigit():
        return None, "Некорректный Telegram ID"

    name = (user_obj.get("first_name") or user_obj.get("username") or f"Игрок {uid[-4:]}").strip()[:32]
    username = (user_obj.get("username") or "").strip()[:32]
    return {"id": uid, "name": name, "username": username}, None


def auth_request_user(data: dict):
    init_data = str(data.get("initData", "")).strip()
    user, err = verify_telegram_init_data(init_data)
    if err:
        return None, (jsonify({"ok": False, "error": err}), 401)
    if user["id"] in BANNED_UIDS:
        logger.warning("BANNED USER BLOCKED: uid=%s name=%s", user["id"], user["name"])
        return None, (jsonify({"ok": False, "error": "Аккаунт заблокирован"}), 403)
    return user, None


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

    if not raid or not isinstance(raid, dict) or now >= int(raid.get("endsAt", 0) or 0):
        prev_level = int(raid.get("level", 0) or 0) if isinstance(raid, dict) else 0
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


@app.route("/api/player/sync", methods=["POST"])
def player_sync():
    """Защищённое обновление прогресса игрока в /players/{uid}."""
    if not FIREBASE_DB_SECRET:
        return jsonify({"ok": False, "error": "Сервер не настроен"}), 500

    data = request.get_json(silent=True) or {}
    user, err_resp = auth_request_user(data)
    if err_resp:
        return err_resp

    uid = user["id"]
    name = user["name"]

    try:
        mana = int(float(data.get("mana", 0)))
        lifetime = int(float(data.get("lifetimeEarned", 0)))
        shards = int(float(data.get("shards", 0)))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Некорректные числа"}), 400

    if mana < 0 or lifetime < 0 or shards < 0:
        return jsonify({"ok": False, "error": "Отрицательные значения запрещены"}), 400
    if shards > 5000:
        logger.warning("SUSPICIOUS SHARDS: uid=%s name=%s shards=%s", uid, name, shards)
        return jsonify({"ok": False, "error": "Превышен допустимый лимит Осколков"}), 400

    try:
        auth = {"auth": FIREBASE_DB_SECRET}
        player_url = f"{FIREBASE_DB_URL}/players/{uid}.json"
        prev_resp = requests.get(player_url, params=auth, timeout=10)
        prev = prev_resp.json() if prev_resp.status_code == 200 and isinstance(prev_resp.json(), dict) else {}

        prev_lifetime = int(prev.get("lifetimeEarned", 0) or 0)
        prev_shards = int(prev.get("shards", 0) or 0)
        prev_updated = int(prev.get("updatedAt", 0) or 0)
        now_ms = int(time.time() * 1000)

        # Защита от резкого скачка Осколков (> 200 за одну синхронизацию — логируем и отклоняем)
        if prev and shards - prev_shards > 200:
            logger.warning(
                "SUSPICIOUS SHARD JUMP: uid=%s name=%s prev=%s new=%s",
                uid, name, prev_shards, shards,
            )

        if prev_lifetime > 0 and lifetime > prev_lifetime and prev_updated > 0:
            dt_sec = max(1, (now_ms - prev_updated) / 1000.0)
            gain_rate = (lifetime - prev_lifetime) / dt_sec
            if gain_rate > 1e12:
                logger.warning(
                    "SUSPICIOUS MANA RATE: uid=%s name=%s rate=%.2e/s dt=%.1fs prev=%s new=%s",
                    uid, name, gain_rate, dt_sec, prev_lifetime, lifetime,
                )

        safe_lifetime = max(prev_lifetime, lifetime)

        payload = {
            "name": name,
            "mana": mana,
            "lifetimeEarned": safe_lifetime,
            "shards": shards,
            "updatedAt": now_ms,
        }
        requests.patch(player_url, params=auth, json=payload, timeout=10)
        return jsonify({"ok": True}), 200
    except Exception as e:
        logger.exception("Player sync error: %s", e)
        return jsonify({"ok": False, "error": "Ошибка сохранения"}), 500


@app.route("/api/referral/register", methods=["POST"])
def referral_register():
    """Засчитывает реферала на сервере (поскольку /players закрыт на запись с клиента)."""
    if not FIREBASE_DB_SECRET:
        return jsonify({"ok": False, "error": "Сервер не настроен"}), 500

    data = request.get_json(silent=True) or {}
    user, err_resp = auth_request_user(data)
    if err_resp:
        return err_resp

    uid = user["id"]
    inviter_id = str(data.get("inviter_id", "")).strip()
    if not is_valid_uid(inviter_id) or inviter_id == uid or inviter_id in BANNED_UIDS:
        return jsonify({"ok": False, "error": "Некорректный пригласивший"}), 400

    try:
        auth = {"auth": FIREBASE_DB_SECRET}
        used_url = f"{FIREBASE_DB_URL}/referrals_used/{uid}.json"
        if requests.get(used_url, params=auth, timeout=10).json() is not None:
            return jsonify({"ok": True, "already": True}), 200

        requests.put(used_url, params=auth, json=inviter_id, timeout=10)

        inv_url = f"{FIREBASE_DB_URL}/players/{inviter_id}.json"
        inv_data = requests.get(inv_url, params=auth, timeout=10).json()
        if not isinstance(inv_data, dict):
            return jsonify({"ok": True, "counted": False}), 200

        new_count = int(inv_data.get("referralCount", 0) or 0) + 1
        patch_data = {"referralCount": new_count}
        if new_count >= REFERRAL_TARGET and not inv_data.get("ref10Rewarded"):
            patch_data["ref10Rewarded"] = True
            patch_data["pendingShards"] = int(inv_data.get("pendingShards", 0) or 0) + REFERRAL_SHARDS

        requests.patch(inv_url, params=auth, json=patch_data, timeout=10)
        return jsonify({"ok": True, "counted": True}), 200
    except Exception as e:
        logger.exception("Referral register error: %s", e)
        return jsonify({"ok": False, "error": "Ошибка сервера"}), 500


@app.route("/api/referral/claim", methods=["POST"])
def referral_claim():
    """Выдаёт накопленные реферальные Осколки (pendingShards) на сервере."""
    if not FIREBASE_DB_SECRET:
        return jsonify({"ok": False, "error": "Сервер не настроен"}), 500

    data = request.get_json(silent=True) or {}
    user, err_resp = auth_request_user(data)
    if err_resp:
        return err_resp

    uid = user["id"]
    try:
        auth = {"auth": FIREBASE_DB_SECRET}
        pending_url = f"{FIREBASE_DB_URL}/players/{uid}/pendingShards.json"
        amount = requests.get(pending_url, params=auth, timeout=10).json()
        amount = int(amount or 0)
        if amount > 0:
            requests.put(pending_url, params=auth, json=0, timeout=10)
        return jsonify({"ok": True, "shards": amount}), 200
    except Exception as e:
        logger.exception("Referral claim error: %s", e)
        return jsonify({"ok": False, "error": "Ошибка сервера"}), 500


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
    user, err_resp = auth_request_user(data)
    if err_resp:
        return err_resp

    user_id = user["id"]
    code = str(data.get("code", "")).strip().upper()

    if not code:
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
        raw_dmg = raid.get("damage") or {}
        dmg_map = {
            k: v for k, v in raw_dmg.items()
            if k not in BANNED_UIDS and isinstance(v, dict)
        }
        leaderboard = sorted(
            [
                {"uid": k, "name": v.get("name", f"Игрок {k[-4:]}"), "damage": v.get("total", 0)}
                for k, v in dmg_map.items()
            ],
            key=lambda x: x["damage"],
            reverse=True,
        )

        my_dmg = dmg_map.get(uid, {}).get("total", 0) if uid and uid not in BANNED_UIDS else 0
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
    user, err_resp = auth_request_user(data)
    if err_resp:
        return err_resp

    uid = user["id"]
    username = user["name"][:24]
    try:
        raw_damage = int(data.get("damage", 0))
    except (TypeError, ValueError):
        raw_damage = 0

    if raw_damage <= 0:
        return jsonify({"ok": False, "error": "Некорректные данные"}), 400

    damage = min(raw_damage, 250000)

    try:
        auth = {"auth": FIREBASE_DB_SECRET}
        raid = get_or_create_raid()
        if raid.get("defeated"):
            return jsonify({"ok": False, "error": "Босс уже повержен!"}), 400

        now = int(time.time())
        dmg_url = f"{FIREBASE_DB_URL}/raid/current/damage/{uid}.json"
        prev_resp = requests.get(dmg_url, params=auth, timeout=10)
        prev = prev_resp.json() if prev_resp.status_code == 200 and isinstance(prev_resp.json(), dict) else {}

        last_hit = int(prev.get("lastHit", 0) or 0)
        delta_sec = (now - last_hit) if last_hit > 0 else None

        if RAID_HIT_COOLDOWN_SEC > 0 and delta_sec is not None and delta_sec < RAID_HIT_COOLDOWN_SEC:
            wait_sec = RAID_HIT_COOLDOWN_SEC - delta_sec
            logger.warning("RAID FAST HIT: uid=%s name=%s delta=%ss", uid, username, delta_sec)
            return jsonify({"ok": False, "error": f"Подожди {wait_sec} сек. перед следующей атакой"}), 429

        new_hp = max(0, int(raid["hp"]) - damage)
        defeated = new_hp == 0
        hits = int(prev.get("hits", 0) or 0) + 1
        max_raw = max(int(prev.get("maxRawDamage", 0) or 0), raw_damage)
        new_total = int(prev.get("total", 0) or 0) + damage

        entry = {
            "name": username,
            "total": new_total,
            "hits": hits,
            "lastHit": now,
            "lastHitUtc": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(now)),
            "lastRawDamage": raw_damage,
            "maxRawDamage": max_raw,
        }
        if delta_sec is not None:
            entry["lastDeltaSec"] = delta_sec

        requests.put(dmg_url, params=auth, json=entry, timeout=10)
        requests.patch(
            f"{FIREBASE_DB_URL}/raid/current.json",
            params=auth,
            json={"hp": new_hp, "defeated": defeated},
            timeout=10,
        )

        logger.info("RAID HIT: uid=%s name=%s raw=%s applied=%s total=%s hits=%s", uid, username, raw_damage, damage, new_total, hits)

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
    user, err_resp = auth_request_user(data)
    if err_resp:
        return err_resp

    uid = user["id"]
    try:
        auth = {"auth": FIREBASE_DB_SECRET}
        raid = get_or_create_raid()
        if not raid.get("defeated"):
            return jsonify({"ok": False, "error": "Босс ещё жив"}), 400

        raw_dmg = raid.get("damage") or {}
        dmg_map = {
            k: v for k, v in raw_dmg.items()
            if k not in BANNED_UIDS and isinstance(v, dict)
        }
        if uid not in dmg_map:
            return jsonify({"ok": False, "error": "Ты не участвовал в бою"}), 400

        claimed_map = raid.get("claimed") or {}
        if claimed_map.get(uid):
            return jsonify({"ok": False, "error": "Награда уже получена"}), 400

        sorted_uids = sorted(
            dmg_map.keys(),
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

        logger.info("RAID CLAIM: uid=%s rank=%s shards=%s", uid, rank, bonus_shards)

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
