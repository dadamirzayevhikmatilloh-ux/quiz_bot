import os
import json
import logging
from telegram import Update, Poll
from telegram.ext import (
    ApplicationBuilder, CommandHandler, PollAnswerHandler,
    ContextTypes, MessageHandler, filters
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Savollarni yuklash
with open("questions.json", "r", encoding="utf-8") as f:
    ALL_QUESTIONS = json.load(f)

# Foydalanuvchi holati (xotira)
user_state = {}

# /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"Salom, {user.first_name}! 👋\n\n"
        f"📚 *Pul va Banklar* fanidan test!\n"
        f"Jami: *{len(ALL_QUESTIONS)} ta* savol\n\n"
        f"Boshlash uchun /quiz yuboring.\n"
        f"To'xtatish uchun /stop.",
        parse_mode="Markdown"
    )

# /quiz — testni boshlash
async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_state[uid] = {
        "index": 0,
        "correct": 0,
        "wrong": 0,
        "poll_message_id": None,
        "current_correct": None,
    }
    await update.message.reply_text(
        "✅ Test boshlandi! Savollar ketma-ket keladi.\n"
        "Har bir savolga javob bering, keyingisi avtomatik keladi."
    )
    await send_question(update.effective_chat.id, uid, context)

# Savol yuborish
async def send_question(chat_id, uid, context):
    state = user_state.get(uid)
    if not state:
        return

    idx = state["index"]
    if idx >= len(ALL_QUESTIONS):
        await finish_quiz(chat_id, uid, context)
        return

    q = ALL_QUESTIONS[idx]
    options = q["options"]
    correct_id = q["correct_option_id"]

    # correct_option_id doim range ichida bo'lishi kerak
    if correct_id >= len(options):
        correct_id = 0

    msg = await context.bot.send_poll(
        chat_id=chat_id,
        question=f"❓ {idx+1}/{len(ALL_QUESTIONS)}: {q['question']}",
        options=options,
        type=Poll.QUIZ,
        correct_option_id=correct_id,
        is_anonymous=False,
        open_period=30,  # 30 soniya
    )

    state["poll_message_id"] = msg.message_id
    state["poll_id"] = msg.poll.id
    state["current_correct"] = correct_id

    # poll_id → uid mapping (PollAnswer uchun)
    context.bot_data[msg.poll.id] = uid

# Poll javobi
async def handle_poll_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = update.poll_answer
    poll_id = answer.poll_id
    uid = context.bot_data.get(poll_id)

    if uid is None:
        return

    state = user_state.get(uid)
    if not state:
        return

    selected = answer.option_ids[0] if answer.option_ids else -1
    correct = state["current_correct"]

    if selected == correct:
        state["correct"] += 1
    else:
        state["wrong"] += 1

    state["index"] += 1

    # Keyingi savolni yuborish
    chat_id = answer.user.id  # DM uchun
    await send_question(chat_id, uid, context)

# Test tugashi
async def finish_quiz(chat_id, uid, context):
    state = user_state.get(uid, {})
    correct = state.get("correct", 0)
    wrong = state.get("wrong", 0)
    total = correct + wrong
    percent = round(correct / total * 100) if total > 0 else 0

    if percent >= 90:
        emoji = "🏆"
        baho = "A'lo!"
    elif percent >= 70:
        emoji = "✅"
        baho = "Yaxshi!"
    elif percent >= 50:
        emoji = "📚"
        baho = "Qoniqarli"
    else:
        emoji = "❌"
        baho = "Qayta o'qing"

    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            f"{emoji} *Test yakunlandi!*\n\n"
            f"✅ To'g'ri: *{correct}* ta\n"
            f"❌ Noto'g'ri: *{wrong}* ta\n"
            f"📊 Natija: *{percent}%*\n"
            f"🎯 Baho: *{baho}*\n\n"
            f"Qayta boshlash: /quiz"
        ),
        parse_mode="Markdown"
    )
    user_state.pop(uid, None)

# /stop
async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    user_state.pop(uid, None)
    await update.message.reply_text("⛔ Test to'xtatildi. Qayta boshlash: /quiz")

# /help
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Buyruqlar:*\n"
        "/start — Botni ishga tushirish\n"
        "/quiz — Testni boshlash\n"
        "/stop — Testni to'xtatish\n"
        "/help — Yordam",
        parse_mode="Markdown"
    )

def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise ValueError("BOT_TOKEN muhit o'zgaruvchisi o'rnatilmagan!")

    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("quiz", quiz))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(PollAnswerHandler(handle_poll_answer))

    logger.info("Bot ishga tushdi...")
    app.run_polling()

if __name__ == "__main__":
    main()
