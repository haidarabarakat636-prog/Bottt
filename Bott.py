from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

ADMIN_ID = 1169026284
TOKEN = "9141148325:AAFXefH9GXJUQUUr402d54tCrhjDXgdO-GU"
SHAMCASH_INFO = "8371936939553699"


def init_db():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            is_active INTEGER DEFAULT 0
        )
        """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            tx_info TEXT,
            status TEXT DEFAULT 'pending'
        )
        """
    )
    conn.commit()
    conn.close()


def upsert_user(user_id: int, username: str | None):
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO users (user_id, username, is_active)
        VALUES (?, ?, COALESCE((SELECT is_active FROM users WHERE user_id = ?), 0))
        ON CONFLICT(user_id) DO UPDATE SET username = excluded.username
        """,
        (user_id, username or "", user_id),
    )
    conn.commit()
    conn.close()


def create_payment(user_id: int, tx_info: str) -> int:
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute(
        "INSERT INTO payments (user_id, tx_info, status) VALUES (?, ?, 'pending')",
        (user_id, tx_info),
    )
    payment_id = c.lastrowid
    conn.commit()
    conn.close()
    return payment_id


def set_payment_status(payment_id: int, status: str):
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("UPDATE payments SET status = ? WHERE id = ?", (status, payment_id))
    row = c.execute(
        "SELECT user_id FROM payments WHERE id = ?", (payment_id,)
    ).fetchone()
    if row and status == "approved":
        c.execute(
            "UPDATE users SET is_active = 1 WHERE user_id = ?", (row[0],)
        )
    conn.commit()
    conn.close()
    return row[0] if row else None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    upsert_user(user.id, user.username)

    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "أرسلت التحويل / تأكيد الدفع", callback_data="ask_tx"
                )
            ]
        ]
    )
    await update.message.reply_text(
        "أهلاً بك في البوت!\n\n"
        f"للتفعيل، حوّل المبلغ إلى حساب شام كاش:\n{SHAMCASH_INFO}\n\n"
        "بعد التحويل، اضغط الزر بالأسفل وأرسل رقم العملية أو تفاصيل التحويل.",
        reply_markup=keyboard,
    )


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "ask_tx":
        context.user_data["awaiting_tx"] = True
        await query.message.reply_text(
            "اكتب الآن رقم العملية أو وصف التحويل (مثال: تحويل 100$ من حسابي)."
        )
        return

    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("هذا الإجراء مخصص للأدمن فقط.")
        return

    if data.startswith("approve_") or data.startswith("reject_"):
        action, payment_id_str = data.split("_", 1)
        payment_id = int(payment_id_str)
        status = "approved" if action == "approve" else "rejected"
        user_id = set_payment_status(payment_id, status)

        await query.edit_message_text(
            query.message.text
            + f"\n\nالحالة: {'تم التأكيد ✅' if status == 'approved' else 'مرفوض 

        if user_id:
            msg = (
                "تم تأكيد وصول التحويل وتفعيل حسابك بنجاح ✅"
                if status == "approved"
                else "لم يتم تأكيد التحويل ❌ يرجى مراجعة الإدارة."
            )
            await context.bot.send_message(chat_id=user_id, text=msg)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    upsert_user(user.id, user.username)

    if not context.user_data.get("awaiting_tx"):
        await update.message.reply_text("استخدم /start لعرض تعليمات التحويل.")
        return

    context.user_data["awaiting_tx"] = False
    tx_info = update.message.text.strip()
    payment_id = create_payment(user.id, tx_info)

    admin_keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "تأكيد الوصول ✅", callback_data=f"approve_{payment_id}"
                ),
                InlineKeyboardButton(
                    "لم يصل ❌", callback_data=f"reject_{payment_id}"
                ),
            ]
        ]
    )

    user_label = f"@{user.username}" if user.username else "بدون يوزر"
    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=(
            f"طلب تأكيد تحويل #{payment_id}\n"
            f"المستخدم: {user.full_name} ({user_label})\n"
            f"ID: {user.id}\n"
            f"التفاصيل: {tx_info}"
        ),
        reply_markup=admin_keyboard,
    )

    await update.message.reply_text(
        "تم إرسال طلبك للأدمن للمراجعة، سنخبرك فور التأكيد."
    )


def main():
    init_db()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()


if __name__ == "__main__":
    main()
