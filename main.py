import os
import sqlite3
from typing import Dict, Any
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# --- الإعدادات ---
ADMIN_ID = int(os.getenv("ADMIN_ID", "1169026284"))
TOKEN = os.getenv("BOT_TOKEN", "9141148325:AAFXefH9GXJUQUUr402d54tCrhjDXgdO-GU").strip()
SHAMCASH_ACCOUNT = "8f339e18f24deb768a437bfbe3d6a15f"  #[span_1](start_span)[span_1](end_span)
SHAMCASH_CURRENCY = "SYP"
QR_IMAGE_PATH = os.getenv("QR_IMAGE_PATH", "shamcash_qr.jpg")

# --- قاعدة البيانات ---
DB_NAME = "bot_data.db"


def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            password TEXT,
            wallet_balance REAL DEFAULT 0,
            manual_chat INTEGER DEFAULT 0
        )
    """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount_note TEXT,
            status TEXT DEFAULT 'pending'
        )
    """
    )
    conn.commit()
    conn.close()


def db_execute(query, params=()):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(query, params)
    conn.commit()
    conn.close()


def db_fetch(query, params=()):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(query, params)
    result = cursor.fetchone()
    conn.close()
    return result


# --- حالة المستخدمين ---
user_state: Dict[int, str] = {}
temp_data: Dict[int, Dict[str, Any]] = {}


def init_user(user_id):
    if not db_fetch("SELECT user_id FROM users WHERE user_id = ?", (user_id,)):
        db_execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))


def is_manual_chat(user_id):
    row = db_fetch("SELECT manual_chat FROM users WHERE user_id = ?", (user_id,))
    return row and row[0] == 1


# --- الدوال الأساسية ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    init_user(user_id)

    if is_manual_chat(user_id):
        return

    welcome_text = (
        "👑 أهلاً بك يا ملك 👑 في جبلة_بوت\n\n"
        f"رصيد محفظة البوت: 0 {SHAMCASH_CURRENCY}\n"
        "نقاط الولاء: 0 نقطة\n"
        f"ايدي: {user_id}\n\n"
        "حساب ichancy وشحنه"
    )

    keyboard = [
        [
            InlineKeyboardButton("سحب من محفظة البوت", callback_data="none"),
            InlineKeyboardButton("شحن محفظة البوت", callback_data="charge_menu"),
        ],
        [
            InlineKeyboardButton("شروط الاستخدام", callback_data="terms"),
            InlineKeyboardButton("ارسال رسالة للدعم", callback_data="support"),
        ],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)
    if update.message:
        await update.message.reply_text(welcome_text, reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.reply_text(welcome_text, reply_markup=reply_markup)


# --- معالجة الأزرار ---
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = query.data

    if data == "charge_menu":
        keyboard = [
            [InlineKeyboardButton(f"Sham Cash ({SHAMCASH_CURRENCY})", callback_data="charge_shamcash")],
            [InlineKeyboardButton("رجوع", callback_data="back_to_main")],
        ]
        await query.edit_message_text("قائمة طرق الدفع:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif data == "charge_shamcash":
        user_state[user_id] = "waiting_tx_id"
        caption = (
            f"**شحن عبر شام كاش ({SHAMCASH_CURRENCY})**\n\n"
            "يرجى تحويل المبلغ إلى المحفظة التالية:\n"
            f"`{SHAMCASH_ACCOUNT}`\n\n"
            "⚠️ يرجى نسخ عنوان المحفظة والتحويل إليه بدقة.\n"
            "بعد التحويل، أرسل **رقم العملية** أو صورة الإثبات هنا للتحقق:"
        )

        if os.path.exists(QR_IMAGE_PATH):
            with open(QR_IMAGE_PATH, "rb") as photo:
                await query.message.reply_photo(photo=photo, caption=caption, parse_mode="Markdown")
        else:
            await query.message.reply_text(caption, parse_mode="Markdown")

    elif data == "terms":
        await query.edit_message_text(
            "⚠️ شروط استخدام البوت:\n"
            "1- هذا البوت مخصص للترفيه والسحب.\n"
            "2- يمنع التلاعب بالأرصدة.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("رجوع", callback_data="back_to_main")]]),
        )

    elif data == "support":
        await query.edit_message_text(
            "الدعم المباشر:\nيمكنك التواصل مباشرة مع حساب الدعم على تيليغرام:\n@Jableh_Support9",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("رجوع", callback_data="back_to_main")]]),
        )

    elif data == "back_to_main":
        user_state.pop(user_id, None)
        await start(update, context)


# --- معالجة الرسائل ---
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text or update.message.caption or ""

    # وضع تدخل الأدمن (بالرد على رسالة موجّهة)
    if user_id == ADMIN_ID and update.message.reply_to_message:
        rep = update.message.reply_to_message
        target_id = None
        if rep.forward_from:
            target_id = rep.forward_from.id
        elif rep.text and "ايدي:" in rep.text:
            try:
                target_id = int(rep.text.split("ايدي:")[1].splitlines()[0].strip())
            except ValueError:
                target_id = None

        if target_id:
            try:
                await context.bot.send_message(chat_id=target_id, text=text)
                await update.message.reply_text("تم إرسال الرد للمستخدم.")
            except Exception as e:
                await update.message.reply_text(f"فشل الإرسال: {e}")
            return

    # توجيه رسائل المستخدمين العاديين للأدمن في وضع الشات اليدوي
    if is_manual_chat(user_id):
        await context.bot.forward_message(
            chat_id=ADMIN_ID, from_chat_id=user_id, message_id=update.message.message_id
        )
        return

    # التسجيل اليدوي
    if user_id in user_state:
        state = user_state[user_id]

        if state == "waiting_username":
            temp_data[user_id]["username"] = text
            user_state[user_id] = "waiting_password"
            await update.message.reply_text("تم حفظ الاسم. الآن أرسل كلمة المرور:")

        elif state == "waiting_password":
            password = text
            username = temp_data[user_id]["username"]
            db_execute(
                "UPDATE users SET username = ?, password = ? WHERE user_id = ?",
                (username, password, user_id),
            )
            user_state.pop(user_id)

            response = (
                f"🎉 مبروك! تم إنشاء حسابك على إيشانسي.\n\n"
                f"👤 اسم المستخدم: {username}\n"
                f"🔑 كلمة المرور: {password}\n\n"
                "✓ تم ربط حسابك بالبوت! يمكنك الآن استخدام أزرار الشحن."
            )
            keyboard = [
                [InlineKeyboardButton("شحن محفظة البوت", callback_data="charge_menu")],
                [InlineKeyboardButton("القائمة الرئيسية", callback_data="back_to_main")],
            ]
            await update.message.reply_text(response, reply_markup=InlineKeyboardMarkup(keyboard))

        elif state == "waiting_tx_id":
            tx_note = text if text else "[صورة إثبات تحويل]"
            db_execute(
                "INSERT INTO transactions (user_id, amount_note) VALUES (?, ?)",
                (user_id, tx_note),
            )
            user_state.pop(user_id)

            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"طلب شحن جديد\nايدي: {user_id}\nالبيان: {tx_note}",
            )
            if update.message.photo:
                await context.bot.forward_message(
                    chat_id=ADMIN_ID, from_chat_id=user_id, message_id=update.message.message_id
                )

            await update.message.reply_text("تم استلام بيانات التحويل. سيتم التحقق وإضافة الرصيد قريباً.")


# --- أوامر التدخل اليدوي للأدمن ---
async def admin_override(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    if not context.args:
        await update.message.reply_text("مثال: /admin_chat 123456")
        return
    target_id = context.args[0]
    db_execute("UPDATE users SET manual_chat = 1 WHERE user_id = ?", (target_id,))
    await update.message.reply_text(f"تم تفعيل وضع الشات اليدوي للمستخدم {target_id}.")


async def admin_stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    if not context.args:
        await update.message.reply_text("مثال: /stop_chat 123456")
        return
    target_id = context.args[0]
    db_execute("UPDATE users SET manual_chat = 0 WHERE user_id = ?", (target_id,))
    await update.message.reply_text(f"تم إيقاف وضع الشات اليدوي للمستخدم {target_id}.")


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN غير مضبوط.")
    init_db()
    application = ApplicationBuilder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin_chat", admin_override))
    application.add_handler(CommandHandler("stop_chat", admin_stop))

    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler((filters.TEXT | filters.PHOTO) & ~filters.COMMAND, message_handler))

    application.run_polling()


if __name__ == "__main__":
    main()
