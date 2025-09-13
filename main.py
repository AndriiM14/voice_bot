#!/usr/bin/env python3

import os
from dotenv import load_dotenv
from datetime import datetime
from pydub import AudioSegment
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, CallbackQueryHandler, MessageHandler, filters

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
MUSIC_DIR = os.getenv("MUSIC_DIR") 
EXPORT_DIR = os.getenv("EXPORT_DIR")

voice_mode: None | str = None
selected_music: None | str = None


def combine_audio(voice_memo_path: str, bg_music_path: str, db_reduction: int = 10) -> str:
    """
    Returns path to combined audio file.
    """

    voice = AudioSegment.from_file(voice_memo_path)
    bg_music = AudioSegment.from_file(bg_music_path)
    bg_music = bg_music - db_reduction

    if (len(bg_music) < len(voice)):
        times = len(voice) // len(bg_music) + 1
        bg_music = bg_music * times
    else:
        bg_music = bg_music[:len(voice)]

    print(f"Voice duration: {len(voice)} ms")
    print(f"Background music duration: {len(bg_music)} ms")

    print("\n\nCombining audio...")
    combined = voice.overlay(bg_music)
    print("Exporting combined audio...")


    export_path = f"{EXPORT_DIR}/{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}"
    combined.export(export_path, format="ogg", codec="libopus")

    return export_path


def list_music() -> list[str]:
    return [f for f in os.listdir(MUSIC_DIR) if os.path.isfile(os.path.join(MUSIC_DIR, f))]

async def handle_menu(update: Update, _: ContextTypes.DEFAULT_TYPE):
    print("Handling menu...")
    buttons = [
        [InlineKeyboardButton("🎧 Наложить музыку", callback_data="combine_audio")]
    ]

    reply_markup = InlineKeyboardMarkup(buttons)
    await update.message.reply_text("Выберите действие:", reply_markup=reply_markup)

def extract_music_name(path: str) -> str:
    [fullname, _] = path.split(".")
    [name, _] = fullname.split("#")

    return name


def extract_db(path: str) -> int:
    [fullname, _] = path.split(".")
    [_, db] = fullname.split("#")

    return int(db)


def get_music_buttons() -> InlineKeyboardMarkup:
    music_list = list_music()
    print(f"Available music: {music_list}")

    buttons = [
        [InlineKeyboardButton(f"🎵 {extract_music_name(f)}", callback_data=f"bg_music_{f}")]
        for f in music_list
    ]

    return InlineKeyboardMarkup(buttons)


async def handle_options(update: Update, _: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "combine_audio":
        print("Combining audio...")
        print("Waiting for voice message...")

        music_buttons = get_music_buttons()
        await query.edit_message_text(text="Выберите фоновую музыку:", reply_markup=music_buttons)

    elif query.data.startswith("bg_music_"):
        global selected_music
        global voice_mode

        selected_music = query.data.replace("bg_music_", "")

        print(f"Selected music: {selected_music}")
        voice_mode = "combine_audio"

        await query.edit_message_text(text=f"Вы выбрали музыку: {selected_music}\nТеперь отправьте голосовое сообщение.")


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global voice_mode

    if (voice_mode is None):
        await update.message.reply_text("Пожалуйста, сначала выберите действие из меню: /menu.")
        return

    voice = update.message.voice
    voice_file = await voice.get_file()
    voice_path = f"{voice.file_id}.ogg"
    await voice_file.download_to_drive(voice_path)

    if (voice_mode == "combine_audio"):
        print("Combining audio...")
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Обрабатываю ваше голосовое сообщение...")
        global selected_music

        if (selected_music is None):

            music_buttons = get_music_buttons()
            await update.message.reply_text("Пожалуйста, сначала выберите фоновую музыку.", reply_markup=music_buttons)
            return
        
        db_reduction = extract_db(selected_music)
        print(f"Using dB reduction: {db_reduction}")
        combined_path = combine_audio(voice_path, f"{MUSIC_DIR}/{selected_music}", db_reduction=db_reduction)
        await context.bot.send_voice(chat_id=update.effective_chat.id, voice=open(combined_path, 'rb'))
        print("Audio sent.")

        voice_mode = None
        selected_music = None

        os.remove(combined_path)

    os.remove(voice_path)


if __name__ == "__main__":
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", handle_menu))
    app.add_handler(CommandHandler("menu", handle_menu))
    app.add_handler(CallbackQueryHandler(handle_options))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))

    print("Starting bot...")
    app.run_polling()