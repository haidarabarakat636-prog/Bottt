import os
import sqlite3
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
TOKEN = os.getenv("BOT_TOKEN", "PUT_YOUR_NEW_TOKEN_HERE")
SHAMCASH_INFO = "8371936939553699"

# اتصال واحد يُعاد استخدامه مع قفل بسيط لتفادي التضارب بين الخيوط
DB_PATH = os.getenv("DB_PATH", "users.db")
DB_CONN = sqlite3.connect(DB_PATH, check_same_thread=False)
DB_CONN.row_factory = sqlite3.Row


def init_db() -> None:
    with DB_CONN:
        DB_CONN.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                is_active INTEGER DEFAULT 0
            )
            """
        )
        DB_CONN.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                tx_info TEXT,
                status TEXT DEFAULT 'pending'
            )
            """
        )


def upsert_user(user_id: int, username: str) -> None:
    with DB_CONN:
        DB_CONN.execute(
            """
            INSERT INTO users (user_id, username)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET username = excluded.username
            """,
            (user_id, username),
        )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.message:
        return

    upsert_user(user.id, user.username or "")
    row = DB_CONN.execute(
        "SELECT is_active FROM users WHERE user_id = ?", (user.id,)
    ).fetchone()

    if not row or row["is_active"] == 0:
        await update.message.reply_text(
            "أهلاً بك في البوت! حسابك بانتظار التفعيل من الإدارة."
        )
    else:
        await update.message.reply_text("أهلاً بك مجدداً! حسابك مفعل.")


def main() -> None:
    init_db()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.run_polling()


if __name__ == "__main__":
    main()
