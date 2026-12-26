import os
import json
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN", "PUT_YOUR_BOT_TOKEN_HERE")
SHAMCASH_WALLET = os.getenv("SHAMCASH_WALLET", "8f339e18f24deb768a437bfbe3d6a15f")
QR_IMAGE_PATH = "shamcash_qr.jpg"
USERS_FILE = "users.json"


def load_users() -> dict:
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_users(data: dict) -> None:
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("شحن محفظة البوت (ShamCash)", callback_data="deposit_shamcash")],
        [InlineKeyboardButton("رصيد المحفظة", callback_data="balance")],
        [InlineKeyboardButton("إرسال رسالة للدعم", callback_data="support")],
        [InlineKeyboardButton("شروط الاستخدام", callback_data="terms")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    name = user.first_name or "ملك"

    text = (
        f"أهلاً بك يا {name} 👋\n"
        f"أهلاً بك في بوت آيشانسي العالمي 🌍\n\n"
        "اختر أحد الخيارات التالية للمتابعة:"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("هل تملك حساب؟", callback_data="has_account")],
        [InlineKeyboardButton("إنشاء حساب", callback_data="create_account")],
    ])

    await update.message.reply_text(text, reply_markup=keyboard)


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = str(query.from_user.id)
    users = load_users()
    data = query.data

    if data == "has_account":
        if user_id in users:
            acc = users[user_id]
            await query.edit_message_text(
                f"تم العثور على حسابك ✅\n"
                f"الاسم: {acc.get('full_name')}\n"
                f"الرصيد: {acc.get('balance', 0)} SYP",
                reply_markup=main_menu_keyboard(),
            )
        else:
            context.user_data["awaiting"] = "login_name"
            await query.edit_message_text(
                "لم يتم العثور على حساب مرتبط بمعرفك بعد.\n"
                "أرسل اسم الحساب الذي سجلته سابقاً للتحقق:"
            )

    elif data == "create_account":
        context.user_data["awaiting"] = "register_name"
        await query.edit_message_text(
            "إنشاء حساب جديد 📝\n"
            "أرسل الاسم الكامل الذي تريد استخدامه لحسابك:"
        )

    elif data == "deposit_shamcash":
        caption = (
            "شحن عبر شام كاش (SYP)\n\n"
            f"يرجى تحويل المبلغ إلى المحفظة التالية:\n`{SHAMCASH_WALLET}`\n\n"
            "⚠️ يرجى نسخ عنوان المحفظة والتحويل إليه بدقة.\n"
            "بعد التحويل، أرسل رقم العملية أو صورة الإثبات هنا للتحقق."
        )
        if os.path.exists(QR_IMAGE_PATH):
            with open(QR_IMAGE_PATH, "rb") as photo:
                await query.message.reply_photo(photo=photo, caption=caption, parse_mode="Markdown")
        else:
            await query.message.reply_text(caption, parse_mode="Markdown")

    elif data == "balance":
        acc = users.get(user_id, {"balance": 0})
        await query.message.reply_text(f"رصيد محفظة البوت: {acc.get('balance', 0)} SYP")

    elif data == "support":
        context.user_data["awaiting"] = "support_msg"
        await query.message.reply_text("اكتب رسالتك للدعم وسنقوم بمراجعتها.")

    elif data == "terms":
        await query.message.reply_text("شروط الاستخدام: الالتزام بإرسال بيانات صحيحة وإثباتات تحويل حقيقية.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = str(update.effective_user.id)
    text = (update.message.text or "").strip()
    users = load_users()
    awaiting = context.user_data.get("awaiting")

    if awaiting == "register_name":
        users[user_id] = {
            "full_name": text,
            "balance": 0,
            "status": "pending",
        }
        save_users(users)
        context.user_data.pop("awaiting", None)
        await update.message.reply_text(
            f"تم إنشاء حسابك بنجاح باسم: {text} ✅\n"
            "حسابك بانتظار التفعيل من الإدارة.",
            reply_markup=main_menu_keyboard(),
        )

    elif awaiting == "login_name":
        matched = next((u for u in users.values() if u.get("full_name") == text), None)
        context.user_data.pop("awaiting", None)
        if matched:
            users[user_id] = matched
            save_users(users)
            await update.message.reply_text(
                f"أهلاً بعودتك {matched['full_name']} ✅",
                reply_markup=main_menu_keyboard(),
            )
        else:
            await update.message.reply_text(
                "لم أجد حساباً بهذا الاسم. يمكنك الضغط على /start واختيار «إنشاء حساب»."
            )

    elif awaiting == "support_msg":
        context.user_data.pop("awaiting", None)
        await update.message.reply_text("تم استلام رسالتك وإرسالها للدعم ✅")


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
