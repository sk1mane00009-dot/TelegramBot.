import os
import subprocess
from uuid import uuid4

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

# ---------------- CONFIG ----------------

TOKEN = "8682470757:AAGrw3DGj-eQAiggwILKdEiqxrE31G2bQGw"
TEMP = "audio_tmp"
os.makedirs(TEMP, exist_ok=True)

USER_AUDIO = {}
USER_PROJECT = {}

# ---------------- FFmpeg CORE ----------------

def run(cmd):
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def out_file():
    return os.path.join(TEMP, f"{uuid4()}.mp3")

def apply_ffmpeg(inp, af):
    out = out_file()

    cmd = [
        "ffmpeg", "-y",
        "-i", inp,
        "-af", af,
        out
    ]

    run(cmd)
    return out

# ---------------- PRESETS ----------------

PRESETS = {
    "lofi": "lowpass=f=2500,highpass=f=200,atempo=0.95",
    "phonk": "bass=g=15,atempo=0.85,aecho=0.6:0.7:700:0.3",
    "glitch": "acrusher=8:1:64:0:log,aecho=0.5:0.5:60:0.2",
    "dream": "aecho=0.9:0.9:1500:0.6",
    "clean": "loudnorm"
}

# ---------------- UI ----------------

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎧 Пресеты", callback_data="presets")],
        [InlineKeyboardButton("🎛 FX Chain", callback_data="chain")],
        [InlineKeyboardButton("⚙ Применить Chain", callback_data="apply_chain")],

        [InlineKeyboardButton("✂ Обрезка", callback_data="slice")],
        [InlineKeyboardButton("🔁 Реверс", callback_data="reverse")],
        [InlineKeyboardButton("⚡ Скорость", callback_data="speed")],
        [InlineKeyboardButton("🎚 EQ", callback_data="eq")],
        [InlineKeyboardButton("🎵 Beat FX", callback_data="beat")]
    ])

def presets_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🧊 LoFi", callback_data="p_lofi")],
        [InlineKeyboardButton("💀 Phonk", callback_data="p_phonk")],
        [InlineKeyboardButton("⚡ Glitch", callback_data="p_glitch")],
        [InlineKeyboardButton("🌫 Dream", callback_data="p_dream")],
        [InlineKeyboardButton("🎧 Clean", callback_data="p_clean")],
        [InlineKeyboardButton("⬅ Назад", callback_data="back")]
    ])

# ---------------- START ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎧 AUDIO DAW v4\n\n"
        "📜 Пользовательское соглашение:\n"
        "Я не несу ответственности за загружаемые аудиофайлы и их содержание. "
        "Пользователь полностью отвечает за свой контент.\n\n"
        "──────────────\n"
        "📤 Отправьте аудио файл для начала редактирования."
    )

# ---------------- AUDIO UPLOAD ----------------

async def audio_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user.id

    file = update.message.audio or update.message.voice or update.message.document
    if not file:
        await update.message.reply_text("📤 Отправьте аудио файл")
        return

    tg = await file.get_file()

    path = os.path.join(TEMP, f"{uuid4()}.mp3")
    await tg.download_to_drive(path)

    USER_AUDIO[user] = path
    USER_PROJECT[user] = []

    await update.message.reply_text(
        "✅ Аудио загружено\n\n🎛 Выберите действие:",
        reply_markup=main_menu()
    )

# ---------------- CALLBACK ----------------

async def cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    user = q.from_user.id
    data = q.data

    audio = USER_AUDIO.get(user)

    if data == "back":
        await q.edit_message_text("🎛 Меню:", reply_markup=main_menu())
        return

    if not audio and data != "presets":
        await q.edit_message_text("Сначала загрузите аудио")
        return

    # -------- PRESETS --------
    if data == "presets":
        await q.edit_message_text("🎧 Пресеты:", reply_markup=presets_menu())
        return

    if data.startswith("p_"):
        key = data.replace("p_", "")
        out = apply_ffmpeg(audio, PRESETS.get(key, "loudnorm"))
        USER_AUDIO[user] = out

        await q.edit_message_text(f"🎧 применён пресет: {key}")
        return

    # -------- FX CHAIN --------
    if data == "chain":
        USER_PROJECT[user] = []
        await q.edit_message_text("🎛 FX Chain активен (пиши эффекты текстом)")
        return

    if data == "apply_chain":
        chain = USER_PROJECT.get(user, [])

        if not chain:
            await q.edit_message_text("Chain пуст")
            return

        out = apply_ffmpeg(audio, ",".join(chain))
        USER_AUDIO[user] = out

        USER_PROJECT[user] = []

        await q.edit_message_text("⚙ Chain применён")
        return

    # -------- SIMPLE FX --------

    if data == "reverse":
        out = apply_ffmpeg(audio, "areverse")
        USER_AUDIO[user] = out
        await q.edit_message_text("🔁 reversed")
        return

    if data == "speed":
        out = apply_ffmpeg(audio, "atempo=1.2")
        USER_AUDIO[user] = out
        await q.edit_message_text("⚡ speed applied")
        return

    if data == "eq":
        eq = (
            "equalizer=f=100:width_type=o:width=2:g=5,"
            "equalizer=f=1000:width_type=o:width=2:g=0,"
            "equalizer=f=8000:width_type=o:width=2:g=4"
        )

        out = apply_ffmpeg(audio, eq)
        USER_AUDIO[user] = out

        await q.edit_message_text("🎚 EQ applied")
        return

    if data == "slice":
        out = out_file()

        cmd = [
            "ffmpeg", "-y",
            "-i", audio,
            "-ss", "5",
            "-to", "15",
            out
        ]

        run(cmd)
        USER_AUDIO[user] = out

        await q.edit_message_text("✂ slice done")
        return

    if data == "beat":
        out = apply_ffmpeg(audio, "asetrate=44100*1.1,atempo=1.1,acrusher=5:1:64:0:log")
        USER_AUDIO[user] = out

        await q.edit_message_text("🎵 beat fx applied")
        return

# ---------------- TEXT CHAIN ----------------

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user.id

    if user not in USER_PROJECT:
        return

    USER_PROJECT[user].append(update.message.text)

    await update.message.reply_text("➕ FX добавлен")

# ---------------- MAIN ----------------

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.AUDIO | filters.VOICE | filters.Document.ALL, audio_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("DAW v4 running")
    app.run_polling()

if __name__ == "__main__":
    main()