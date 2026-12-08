import asyncio
import html
import json
import logging
import os
import random
import sqlite3
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from aiohttp import web
from aiogram import BaseMiddleware, Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BotCommand, BufferedInputFile, CallbackQuery, InlineKeyboardMarkup,
    Message, WebAppInfo
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

try:
    from certificate import make_certificate
except Exception:
    make_certificate = None

# ── Environment ──────────────────────────────────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN Environment Variable kiritilmagan.")

BOT_USERNAME = os.getenv("BOT_USERNAME", "").strip().lstrip("@")
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
CHANNELS = [x.strip() for x in os.getenv("CHANNELS", "@Quvonch_mumin616").split(",") if x.strip()]
CHANNEL_URL = os.getenv("CHANNEL_URL", "https://t.me/Quvonch_mumin616").strip()
PORT = int(os.getenv("PORT", "10000"))
TZ = ZoneInfo("Asia/Tashkent")
DB_PATH = os.getenv("DB_PATH", "qorbobo.db")
MAX_CUSTOM = 5
MAX_PLAYERS = 60
router = Router()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("qorbobo")

# ── Database ─────────────────────────────────────────────────────────────────
db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row
db.execute("PRAGMA journal_mode=WAL")
db.executescript("""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, reminder INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS answers(owner INTEGER, q INTEGER, a INTEGER, PRIMARY KEY(owner,q));
CREATE TABLE IF NOT EXISTS custom_q(owner INTEGER, idx INTEGER, text TEXT, opts TEXT, PRIMARY KEY(owner,idx));
CREATE TABLE IF NOT EXISTS attempts(owner INTEGER, friend INTEGER, name TEXT, score INTEGER, total INTEGER, created TEXT,
 PRIMARY KEY(owner,friend));
CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY AUTOINCREMENT, chat INTEGER, organizer INTEGER, status TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS players(game INTEGER, user INTEGER, name TEXT, username TEXT, PRIMARY KEY(game,user));
CREATE TABLE IF NOT EXISTS pairs(game INTEGER, giver INTEGER, receiver INTEGER, PRIMARY KEY(game,giver));
""")
db.commit()

def sql(query, args=(), one=False):
    cur = db.execute(query, args)
    db.commit()
    return cur.fetchone() if one else cur.fetchall()

def esc(value):
    return html.escape(str(value or ""), quote=False)

QUESTIONS = [
    ("Sevimli rangingiz qaysi?", "{n}ning sevimli rangi qaysi?", ["❤️ Qizil","💙 Ko‘k","💚 Yashil","🖤 Qora"]),
    ("Eng yoqtiradigan taomingiz?", "{n}ning eng yoqtiradigan taomi qaysi?", ["🍚 Osh","🍜 Lag‘mon","🍕 Pitsa","🍰 Shirinlik"]),
    ("Yilning eng yaxshi fasli?", "{n} uchun eng yaxshi fasl qaysi?", ["❄️ Qish","🌸 Bahor","☀️ Yoz","🍂 Kuz"]),
    ("Dam olish kunini qanday o‘tkazasiz?", "{n} dam olish kunini qanday o‘tkazadi?", ["😴 Dam olib","👫 Do‘stlar bilan","🎮 O‘yin o‘ynab","🚶 Sayr qilib"]),
    ("Eng katta orzuyingiz?", "{n}ning eng katta orzusi qaysi?", ["✈️ Sayohat","💰 Muvaffaqiyat","⭐ Mashhur bo‘lish","👨‍👩‍👧 Baxtli oila"]),
    ("Qaysi sovg‘ani xohlaysiz?", "{n} qaysi sovg‘adan xursand bo‘ladi?", ["📱 Gadjet","👕 Kiyim","📚 Kitob","🍬 Shirinlik"]),
    ("Siz qaysi toifasiz?", "{n} qaysi toifaga kiradi?", ["🐓 Ertalab faol","🦉 Kechqurun faol"]),
    ("Nimadan ko‘proq cho‘chiysiz?", "{n} nimadan ko‘proq cho‘chiydi?", ["🏔 Balandlik","🌑 Qorong‘ilik","🕷 Hasharot","🎤 Omma oldida gapirish"]),
    ("Yangi yilni qanday kutib olasiz?", "{n} Yangi yilni qanday kutib oladi?", ["🏠 Oila bilan","🎉 Do‘stlar bilan","🛌 Tinch dam olib","🧳 Safarda"]),
    ("Sevimli ichimligingiz?", "{n}ning sevimli ichimligi qaysi?", ["🍵 Choy","☕ Kofe","🧃 Sharbat","🥤 Boshqa"]),
]
DAILY_TASKS = [
    "Bugun bir yaqiningizga samimiy rahmat ayting.",
    "Yangi yil uchun bitta yaxshi maqsad yozing.",
    "Do‘stingizga iliq tilak yuboring.",
    "Bugun yangi bir foydali narsa o‘rganing.",
    "Oilangiz bilan birga vaqt o‘tkazing.",
    "Xonangizdagi bir joyni tartibga keltiring.",
    "Yilning eng yaxshi xotiralaridan birini yozing.",
]

def gift(score, total):
    ratio = score / total if total else 0
    if ratio >= .9: return "🏆 Oltin sovg‘a", "Ajoyib! Siz do‘stingizni juda yaxshi bilasiz."
    if ratio >= .7: return "🎁 Katta sovg‘a", "Juda yaxshi natija! Do‘stligingiz mustahkam."
    if ratio >= .5: return "🍊 Mandarin va konfet", "Yaxshi harakat! Yana ko‘proq suhbatlashing."
    if ratio >= .3: return "🧦 Yong‘oqli paypoq", "Yana biroz tanishib olish kerak."
    return "🪨 Qorbobodan ko‘mir", "Bu safar omad kulib boqmadi. Yana urinib ko‘ring!"

def total_questions(owner):
    return len(QUESTIONS) + sql("SELECT idx FROM custom_q WHERE owner=? ORDER BY idx", (owner,))[-1]["idx"] + 1 if sql("SELECT idx FROM custom_q WHERE owner=? ORDER BY idx", (owner,)) else len(QUESTIONS)

def question_for_friend(owner, name, idx):
    if idx < len(QUESTIONS):
        return QUESTIONS[idx][1].format(n=esc(name)), QUESTIONS[idx][2]
    row = sql("SELECT text,opts FROM custom_q WHERE owner=? AND idx=?", (owner, idx), one=True)
    if not row: return None, None
    return f"✍️ <b>{esc(name)}</b>ning savoli:\n{esc(row['text'])}", json.loads(row["opts"])

def quiz_link(owner):
    username = BOT_USERNAME
    return f"https://t.me/{username}?start=q{owner}" if username else ""

def main_keyboard():
    kb = InlineKeyboardBuilder()
    if WEBAPP_URL:
        kb.button(text="🎮 Mini App", web_app=WebAppInfo(url=WEBAPP_URL))
    kb.button(text="🎄 Test yaratish", callback_data="quiz_create")
    kb.button(text="🔗 Mening havolam", callback_data="my_link")
    kb.button(text="📊 Natijalar", callback_data="results")
    kb.button(text="🎅 Yashirin Qorbobo", callback_data="santa_info")
    kb.button(text="⏳ Yangi yilgacha", callback_data="countdown")
    kb.button(text="🔔 Kunlik eslatma", callback_data="reminder")
    kb.button(text="📢 Kanalimiz", url=CHANNEL_URL)
    kb.button(text="ℹ️ Yordam", callback_data="help")
    kb.adjust(1, 2, 2, 2, 2)
    return kb.as_markup()

def subscribe_keyboard(channels):
    kb = InlineKeyboardBuilder()
    for channel in channels:
        handle = channel.strip()
        url = handle if handle.startswith("https://") else "https://t.me/" + handle.lstrip("@")
        kb.button(text=f"📢 {handle}", url=url)
    kb.button(text="✅ Obunani tekshirish", callback_data="check_sub")
    kb.adjust(1)
    return kb.as_markup()

SUB_TEXT = (
    "🎅 <b>Qorbobo sovg‘asi</b> botidan foydalanish uchun avval kanalimizga obuna bo‘ling.\n\n"
    "1. Quyidagi kanalga kiring.\n2. Obuna bo‘ling.\n3. «Obunani tekshirish» tugmasini bosing."
)

async def check_subscription(bot, user_id):
    missing, broken = [], []
    for channel in CHANNELS:
        try:
            member = await bot.get_chat_member(channel, user_id)
            status = member.status
            is_member = status in ("creator", "administrator", "member") or (
                status == "restricted" and getattr(member, "is_member", False)
            )
            if not is_member:
                missing.append(channel)
        except Exception as exc:
            log.exception("Kanal obunasi tekshirilmadi: %s", channel)
            missing.append(channel)
            broken.append(channel)
    return missing, broken

class SubscriptionMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user and not user.is_bot:
            sql("INSERT INTO users(id,name) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name",
                (user.id, user.first_name or "Do‘st"))
        if not user or user.is_bot or not CHANNELS:
            return await handler(event, data)
        is_private = False
        if isinstance(event, Message):
            is_private = event.chat.type == ChatType.PRIVATE
            if not is_private:
                return await handler(event, data)
        elif isinstance(event, CallbackQuery):
            is_private = bool(event.message and event.message.chat.type == ChatType.PRIVATE)
            if not is_private:
                return await handler(event, data)
            if event.data == "check_sub":
                return await handler(event, data)
        else:
            return await handler(event, data)

        missing, broken = await check_subscription(data["bot"], user.id)
        if not missing:
            return await handler(event, data)

        if isinstance(event, Message):
            # Deep-link parametri tekshiruvdan keyin tiklanadi.
            parts = (event.text or "").split(maxsplit=1)
            if parts and parts[0].startswith("/start") and len(parts) > 1:
                sql("INSERT INTO pending_deeplinks(user,arg) VALUES(?,?) ON CONFLICT(user) DO UPDATE SET arg=excluded.arg",
                    (user.id, parts[1]))
            await event.answer(SUB_TEXT, reply_markup=subscribe_keyboard(missing))
        else:
            await event.answer("Avval kanalga obuna bo‘ling 📢", show_alert=True)
            await event.message.answer(SUB_TEXT, reply_markup=subscribe_keyboard(missing))
        return

# Pending deep links are stored separately.
sql("""CREATE TABLE IF NOT EXISTS pending_deeplinks(user INTEGER PRIMARY KEY,arg TEXT)""")
router.message.middleware(SubscriptionMiddleware())
router.callback_query.middleware(SubscriptionMiddleware())

class CustomQuestion(StatesGroup):
    text = State()
    options = State()

class FriendQuiz(StatesGroup):
    answering = State()

def countdown_text():
    now = datetime.now(TZ)
    target = datetime(now.year + (1 if now.month == 12 and now.day > 31 else 0), 12, 31, 23, 59, 59, tzinfo=TZ)
    # Yangi yil 1-yanvar 00:00
    target = datetime(now.year + 1, 1, 1, 0, 0, 0, tzinfo=TZ)
    delta = target - now
    days = max(0, delta.days)
    hours, rem = divmod(max(0, int(delta.total_seconds())), 3600)
    minutes = (rem // 60)
    return f"⏳ <b>Yangi yilgacha:</b>\n\n🎄 {days} kun, {hours % 24} soat, {minutes} daqiqa qoldi!"

def start_owner_keyboard(owner):
    kb = InlineKeyboardBuilder()
    link = quiz_link(owner)
    if link:
        kb.button(text="📤 Do‘stlarga yuborish", url=f"https://t.me/share/url?url={link}&text=🎅%20Meni%20qanchalik%20bilishingni%20sinab%20ko‘r!")
    kb.button(text="✍️ O‘z savolimni qo‘shish", callback_data="custom_add")
    kb.button(text="📊 Natijalar", callback_data="results")
    kb.button(text="🏠 Menyu", callback_data="menu")
    kb.adjust(1,1,2)
    return kb.as_markup()

def answer_keyboard(prefix, idx, options):
    kb = InlineKeyboardBuilder()
    for i, option in enumerate(options):
        kb.button(text=option[:60], callback_data=f"{prefix}:{idx}:{i}")
    kb.adjust(1)
    return kb.as_markup()

async def start_owner_quiz(message, user_id):
    sql("DELETE FROM answers WHERE owner=?", (user_id,))
    sql("DELETE FROM custom_q WHERE owner=?", (user_id,))
    sql("DELETE FROM attempts WHERE owner=?", (user_id,))
    await message.answer("🎄 <b>Test yaratish boshlandi!</b>\n\nO‘zingiz haqingizda 10 ta savolga javob bering.")
    await ask_owner(message, 0)

async def ask_owner(message, idx, edit=False):
    text, _, options = QUESTIONS[idx]
    body = f"❓ <b>{idx+1}/{len(QUESTIONS)}</b>\n{text}"
    markup = answer_keyboard("own", idx, options)
    if edit:
        try: await message.edit_text(body, reply_markup=markup)
        except TelegramBadRequest: await message.answer(body, reply_markup=markup)
    else:
        await message.answer(body, reply_markup=markup)

@router.message(CommandStart())
async def start(message: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    arg = command.args or ""
    if arg.startswith("q") and arg[1:].isdigit():
        return await friend_intro(message, int(arg[1:]))
    if arg == "santa":
        return await message.answer("✅ Bot tayyor! Guruhga qaytib, «🙋 Qatnashaman» tugmasini bosing.")
    await message.answer(
        "🎅 <b>QORBOBO SOVG‘ASI</b>\n\n"
        "Do‘stlaringiz sizni qanchalik yaxshi bilishini sinab ko‘ring, sertifikat oling "
        "va guruhingizda Yashirin Qorbobo o‘yinini tashkil qiling! 🎁",
        reply_markup=main_keyboard()
    )

@router.callback_query(F.data == "check_sub")
async def check_sub_callback(call: CallbackQuery, bot: Bot):
    missing, broken = await check_subscription(bot, call.from_user.id)
    if missing:
        if broken:
            return await call.answer(
                "⚠️ Obunani tekshirish imkoni bo‘lmadi. Botni kanalda administrator qiling va kanal nomini tekshiring.",
                show_alert=True
            )
        return await call.answer("❌ Hali kanalga obuna bo‘lmagansiz.", show_alert=True)
    await call.answer("✅ Obuna tasdiqlandi!")
    try: await call.message.delete()
    except Exception: pass
    row = sql("SELECT arg FROM pending_deeplinks WHERE user=?", (call.from_user.id,), one=True)
    sql("DELETE FROM pending_deeplinks WHERE user=?", (call.from_user.id,))
    arg = row["arg"] if row else ""
    if arg.startswith("q") and arg[1:].isdigit():
        await friend_intro(call.message, int(arg[1:]))
    else:
        await call.message.answer("🎅 Endi botdan foydalanishingiz mumkin!", reply_markup=main_keyboard())

@router.callback_query(F.data == "quiz_create")
async def create_quiz(call: CallbackQuery):
    await call.answer()
    await start_owner_quiz(call.message, call.from_user.id)

@router.callback_query(F.data.regexp(r"^own:\d+:\d+$"))
async def owner_answer(call: CallbackQuery):
    _, idx, answer = call.data.split(":")
    idx, answer = int(idx), int(answer)
    uid = call.from_user.id
    done = sql("SELECT COUNT(*) AS n FROM answers WHERE owner=?", (uid,), one=True)["n"]
    if idx != done or idx >= len(QUESTIONS):
        return await call.answer()
    sql("INSERT OR REPLACE INTO answers(owner,q,a) VALUES(?,?,?)", (uid, idx, answer))
    await call.answer("Javob saqlandi")
    if idx + 1 < len(QUESTIONS):
        await ask_owner(call.message, idx + 1, edit=True)
    else:
        await call.message.edit_text(
            "🎉 <b>Test tayyor!</b>\n\nEndi havolangizni do‘stlaringizga yuboring. "
            "Ular javob bergach, natijalarni shu botdan ko‘rasiz.",
            reply_markup=start_owner_keyboard(uid)
        )

@router.callback_query(F.data == "my_link")
async def my_link(call: CallbackQuery):
    link = quiz_link(call.from_user.id)
    if not link:
        return await call.answer("Bot username sozlanmagan. BOT_USERNAME ni kiriting.", show_alert=True)
    await call.answer()
    await call.message.answer(f"🔗 <b>Sizning testingiz:</b>\n{link}", reply_markup=start_owner_keyboard(call.from_user.id))

async def friend_intro(message, owner):
    if owner == message.chat.id:
        return await message.answer("O‘zingizning testingizni o‘zingiz yecha olmaysiz 🙂")
    ready = sql("SELECT COUNT(*) AS n FROM answers WHERE owner=?", (owner,), one=True)["n"]
    if ready != len(QUESTIONS):
        return await message.answer("Bu test hali tayyor emas yoki mavjud emas.")
    owner_row = sql("SELECT name FROM users WHERE id=?", (owner,), one=True)
    name = owner_row["name"] if owner_row else "Do‘stingiz"
    kb = InlineKeyboardBuilder()
    kb.button(text="🎮 Testni boshlash", callback_data=f"friend_begin:{owner}")
    await message.answer(f"🎅 <b>{esc(name)}</b> sizni sinovga taklif qildi!\n\nDo‘stingizni qanchalik yaxshi bilasiz?", reply_markup=kb.as_markup())

@router.callback_query(F.data.startswith("friend_begin:"))
async def friend_begin(call: CallbackQuery, state: FSMContext):
    owner = int(call.data.split(":")[1])
    if owner == call.from_user.id:
        return await call.answer("O‘z testingizni yecha olmaysiz.", show_alert=True)
    ready = sql("SELECT COUNT(*) AS n FROM answers WHERE owner=?", (owner,), one=True)["n"]
    if ready != len(QUESTIONS):
        return await call.answer("Test topilmadi.", show_alert=True)
    await state.clear()
    await state.update_data(owner=owner, idx=0, score=0)
    await call.answer()
    await ask_friend(call.message, owner, call.from_user.first_name or "Do‘st", 0)

async def ask_friend(message, owner, friend_name, idx):
    custom_rows = sql("SELECT idx,text,opts FROM custom_q WHERE owner=? ORDER BY idx", (owner,))
    all_count = len(QUESTIONS) + len(custom_rows)
    if idx < len(QUESTIONS):
        prompt, opts = QUESTIONS[idx][1].format(n=esc(sql("SELECT name FROM users WHERE id=?", (owner,), one=True)["name"])), QUESTIONS[idx][2]
    else:
        row = custom_rows[idx-len(QUESTIONS)]
        prompt, opts = f"✍️ <b>Qo‘shimcha savol:</b>\n{esc(row['text'])}", json.loads(row["opts"])
    await message.answer(f"❓ <b>{idx+1}/{all_count}</b>\n{prompt}", reply_markup=answer_keyboard("friend", idx, opts))

@router.callback_query(F.data.regexp(r"^friend:\d+:\d+$"))
async def friend_answer(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not data.get("owner"):
        return await call.answer("Test sessiyasi tugagan. Havolani qayta oching.", show_alert=True)
    _, idx_s, answer_s = call.data.split(":")
    idx, answer = int(idx_s), int(answer_s)
    if idx != data.get("idx"):
        return await call.answer()
    owner = int(data["owner"])
    if idx < len(QUESTIONS):
        correct_row = sql("SELECT a FROM answers WHERE owner=? AND q=?", (owner, idx), one=True)
        correct = correct_row["a"] if correct_row else -1
    else:
        custom = sql("SELECT idx FROM custom_q WHERE owner=? ORDER BY idx", (owner,))
        custom_idx = custom[idx-len(QUESTIONS)]["idx"]
        # Custom savol javobi opts ichida alohida saqlanadi: to‘g‘ri javob birinchi variant.
        correct = 0
    score = data.get("score", 0) + (1 if answer == correct else 0)
    idx += 1
    total = len(QUESTIONS) + len(sql("SELECT idx FROM custom_q WHERE owner=?", (owner,)))
    await call.answer()
    if idx < total:
        await state.update_data(idx=idx, score=score)
        await ask_friend(call.message, owner, call.from_user.first_name or "Do‘st", idx)
    else:
        friend = call.from_user.id
        name = call.from_user.first_name or "Do‘st"
        sql("INSERT OR REPLACE INTO attempts(owner,friend,name,score,total,created) VALUES(?,?,?,?,?,?)",
            (owner, friend, name, score, total, datetime.now(TZ).isoformat()))
        title, comment = gift(score, total)
        await state.clear()
        result = f"🎉 <b>Test yakunlandi!</b>\n\n👤 Ishtirokchi: {esc(name)}\n📊 Natija: <b>{score}/{total}</b>\n🎁 Sovg‘a: <b>{title}</b>\n\n{comment}"
        await call.message.answer(result)
        if make_certificate:
            try:
                image_bytes = make_certificate(name, score, total, title)
                await call.message.answer_photo(BufferedInputFile(image_bytes, filename="qorbobo_sertifikat.png"),
                                                caption="🎓 Qorbobo sovg‘asi — natija sertifikati")
            except Exception:
                log.exception("Sertifikat yaratishda xatolik")

@router.callback_query(F.data == "results")
async def results(call: CallbackQuery):
    rows = sql("SELECT name,score,total,created FROM attempts WHERE owner=? ORDER BY score DESC,created DESC LIMIT 20",
               (call.from_user.id,))
    await call.answer()
    if not rows:
        return await call.message.answer("📊 Hozircha natijalar yo‘q. Avval testingiz havolasini do‘stlaringizga yuboring.")
    lines = ["📊 <b>Test natijalari</b>\n"]
    for i, row in enumerate(rows, 1):
        title, _ = gift(row["score"], row["total"])
        lines.append(f"{i}. {esc(row['name'])} — <b>{row['score']}/{row['total']}</b> {title}")
    await call.message.answer("\n".join(lines))

@router.callback_query(F.data == "custom_add")
async def custom_add(call: CallbackQuery, state: FSMContext):
    count = sql("SELECT COUNT(*) AS n FROM custom_q WHERE owner=?", (call.from_user.id,), one=True)["n"]
    if count >= MAX_CUSTOM:
        return await call.answer(f"Ko‘pi bilan {MAX_CUSTOM} ta qo‘shimcha savol qo‘shish mumkin.", show_alert=True)
    await state.set_state(CustomQuestion.text)
    await call.answer()
    await call.message.answer("✍️ Qo‘shimcha savolingiz matnini yuboring:")

@router.message(CustomQuestion.text)
async def custom_text(message: Message, state: FSMContext):
    text_value = (message.text or "").strip()
    if len(text_value) < 5 or len(text_value) > 250:
        return await message.answer("Savol 5–250 ta belgidan iborat bo‘lsin. Qayta yuboring:")
    await state.update_data(custom_text=text_value)
    await state.set_state(CustomQuestion.options)
    await message.answer("4 ta javob variantini vergul bilan ajratib yuboring.\nMasalan: Birinchi, Ikkinchi, Uchinchi, To‘rtinchi\n\nTo‘g‘ri javob birinchi variant bo‘lishi kerak.")

@router.message(CustomQuestion.options)
async def custom_options(message: Message, state: FSMContext):
    opts = [x.strip() for x in (message.text or "").split(",") if x.strip()]
    if len(opts) != 4 or any(len(x) > 50 for x in opts):
        return await message.answer("Aynan 4 ta, har biri 50 belgidan oshmaydigan variant yuboring.")
    data = await state.get_data()
    owner = message.from_user.id
    count = sql("SELECT COUNT(*) AS n FROM custom_q WHERE owner=?", (owner,), one=True)["n"]
    sql("INSERT INTO custom_q(owner,idx,text,opts) VALUES(?,?,?,?)",
        (owner, len(QUESTIONS)+count, data["custom_text"], json.dumps(opts, ensure_ascii=False)))
    await state.clear()
    await message.answer("✅ Qo‘shimcha savol saqlandi. Eslatma: birinchi variant to‘g‘ri javob hisoblanadi.",
                         reply_markup=start_owner_keyboard(owner))

@router.callback_query(F.data == "countdown")
async def countdown(call: CallbackQuery):
    await call.answer()
    await call.message.answer(countdown_text())

@router.message(Command("kun"))
async def countdown_command(message: Message):
    await message.answer(countdown_text())

@router.callback_query(F.data == "reminder")
async def reminder_toggle(call: CallbackQuery):
    row = sql("SELECT reminder FROM users WHERE id=?", (call.from_user.id,), one=True)
    enabled = not bool(row["reminder"]) if row else True
    sql("INSERT INTO users(id,name,reminder) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET reminder=excluded.reminder",
        (call.from_user.id, call.from_user.first_name or "Do‘st", int(enabled)))
    await call.answer("Kunlik eslatma yoqildi 🔔" if enabled else "Kunlik eslatma o‘chirildi 🔕", show_alert=True)

@router.callback_query(F.data == "santa_info")
async def santa_info(call: CallbackQuery):
    await call.answer()
    await call.message.answer(
        "🎅 <b>Yashirin Qorbobo</b>\n\n"
        "1. Botni guruhga qo‘shing.\n2. Guruhda /qorbobo buyrug‘ini yuboring.\n"
        "3. Ishtirokchilar «🙋 Qatnashaman» tugmasini bosadi.\n4. Tashkilotchi /qura buyrug‘i bilan juftliklarni aniqlaydi.\n\n"
        "Har bir ishtirokchi bitta odamga sovg‘a tayyorlaydi."
    )

@router.message(Command("qorbobo"))
async def santa_create(message: Message, bot: Bot):
    if message.chat.type == ChatType.PRIVATE:
        return await message.answer("Bu buyruqni guruh ichida ishlating.")
    member = await bot.get_chat_member(message.chat.id, message.from_user.id)
    if member.status not in ("creator", "administrator"):
        return await message.answer("Yangi o‘yin ochish uchun guruh administratori bo‘lishingiz kerak.")
    game_id = sql("INSERT INTO games(chat,organizer,status,created) VALUES(?,?,?,?)",
                  (message.chat.id, message.from_user.id, "open", datetime.now(TZ).isoformat()))
    game_id = game_id.lastrowid if hasattr(game_id, "lastrowid") else sql("SELECT last_insert_rowid() AS id", one=True)["id"]
    kb = InlineKeyboardBuilder()
    kb.button(text="🙋 Qatnashaman", callback_data=f"santa_join:{game_id}")
    await message.answer(
        f"🎅 <b>Yashirin Qorbobo boshlandi!</b>\n\nIshtirok etish uchun tugmani bosing.\n"
        f"Ishtirokchilar: 0/{MAX_PLAYERS}\n\nTashkilotchi qur’a uchun /qura buyrug‘ini yuboradi.",
        reply_markup=kb.as_markup()
    )

@router.callback_query(F.data.startswith("santa_join:"))
async def santa_join(call: CallbackQuery):
    game_id = int(call.data.split(":")[1])
    game = sql("SELECT * FROM games WHERE id=? AND status='open'", (game_id,), one=True)
    if not game:
        return await call.answer("Bu o‘yin yopilgan.", show_alert=True)
    count = sql("SELECT COUNT(*) AS n FROM players WHERE game=?", (game_id,), one=True)["n"]
    if count >= MAX_PLAYERS:
        return await call.answer("Ishtirokchilar soni chegaraga yetdi.", show_alert=True)
    sql("INSERT OR IGNORE INTO players(game,user,name,username) VALUES(?,?,?,?)",
        (game_id, call.from_user.id, call.from_user.full_name, call.from_user.username or ""))
    await call.answer("Siz ro‘yxatga qo‘shildingiz! 🎁", show_alert=True)

@router.message(Command("qura"))
async def santa_draw(message: Message, bot: Bot):
    game = sql("SELECT * FROM games WHERE chat=? AND status='open' ORDER BY id DESC LIMIT 1",
               (message.chat.id,), one=True)
    if not game:
        return await message.answer("Faol Yashirin Qorbobo o‘yini topilmadi. /qorbobo deb boshlang.")
    if message.from_user.id != game["organizer"]:
        return await message.answer("Qur’ani faqat o‘yin tashkilotchisi boshlashi mumkin.")
    players = sql("SELECT user,name FROM players WHERE game=?", (game["id"],))
    if len(players) < 3:
        return await message.answer("Qur’a uchun kamida 3 ishtirokchi kerak.")
    receivers = [p["user"] for p in players]
    shuffled = receivers[:]
    for _ in range(100):
        random.shuffle(shuffled)
        if all(a != b for a,b in zip(receivers, shuffled)):
            break
    else:
        return await message.answer("Qur’a tuzilmadi. Qayta urinib ko‘ring.")
    sql("DELETE FROM pairs WHERE game=?", (game["id"],))
    for giver, receiver in zip(receivers, shuffled):
        sql("INSERT INTO pairs(game,giver,receiver) VALUES(?,?,?)", (game["id"], giver, receiver))
        try:
            target = next(p["name"] for p in players if p["user"] == receiver)
            await bot.send_message(giver, f"🎅 <b>Yashirin Qorbobo!</b>\n\nSiz sovg‘a tayyorlaydigan ishtirokchi: <b>{esc(target)}</b>\n\nSir saqlang! 🎁")
        except Exception:
            log.warning("Foydalanuvchiga maxfiy xabar yuborilmadi: %s", giver)
    sql("UPDATE games SET status='drawn' WHERE id=?", (game["id"],))
    await message.answer("🎉 Qur’a yakunlandi! Natijalar ishtirokchilarga shaxsiy xabar orqali yuborildi.")

@router.callback_query(F.data == "menu")
async def menu_callback(call: CallbackQuery):
    await call.answer()
    await call.message.answer("🎅 Asosiy menyu:", reply_markup=main_keyboard())

@router.callback_query(F.data == "help")
async def help_callback(call: CallbackQuery):
    await call.answer()
    await call.message.answer(
        "ℹ️ <b>Yordam</b>\n\n/ start — botni boshlash\n/menu — asosiy menyu\n/kun — Yangi yil hisoblagichi\n"
        "/qorbobo — guruhda Yashirin Qorbobo o‘yini\n/qura — qur’a tashlash\n/cancel — joriy amalni bekor qilish"
    )

@router.message(Command("menu"))
async def menu_command(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("🎅 Asosiy menyu:", reply_markup=main_keyboard())

@router.message(Command("cancel"))
async def cancel_command(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Amal bekor qilindi.", reply_markup=main_keyboard())

async def reminder_loop(bot):
    sent_date = None
    while True:
        now = datetime.now(TZ)
        if now.hour == 9 and now.minute == 0 and sent_date != now.date():
            sent_date = now.date()
            task = random.choice(DAILY_TASKS)
            users = sql("SELECT id FROM users WHERE reminder=1")
            for row in users:
                try:
                    await bot.send_message(row["id"], f"🎄 <b>Qorboboning kunlik eslatmasi</b>\n\n{task}")
                except Exception:
                    log.info("Eslatma yuborilmadi: %s", row["id"])
        await asyncio.sleep(20)

async def health(request):
    return web.json_response({"status": "ok", "service": "Qorbobo Sovgasi Bot"})

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("Health server PORT=%s da ishga tushdi", PORT)
    return runner

async def main():
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)
    me = await bot.get_me()
    global BOT_USERNAME
    BOT_USERNAME = me.username or BOT_USERNAME
    await bot.set_my_commands([
        BotCommand(command="start", description="Botni boshlash"),
        BotCommand(command="menu", description="Asosiy menyu"),
        BotCommand(command="kun", description="Yangi yil hisoblagichi"),
        BotCommand(command="qorbobo", description="Guruhda Yashirin Qorbobo"),
        BotCommand(command="qura", description="Yashirin Qorbobo qur’asi"),
        BotCommand(command="cancel", description="Amalni bekor qilish"),
    ])
    runner = await start_web_server()
    reminder_task = asyncio.create_task(reminder_loop(bot))
    try:
        log.info("Bot ishga tushdi: @%s", BOT_USERNAME)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        reminder_task.cancel()
        await runner.cleanup()
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
