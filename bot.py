from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.filters import Command
import asyncio
import os
import sqlite3
from flask import Flask
import threading

TOKEN = os.getenv("token")

bot = Bot(token=TOKEN, base_url="https://telegram-bot-api.mia.ec/bot")
dp = Dispatcher()

# --- Flask сервер для Render ---
app = Flask(__name__)

@app.route('/')
@app.route('/health')
def health():
    return "OK", 200

def run_flask():
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8080)))

# --- База данных ---
def init_db():
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        exam_type TEXT NOT NULL
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject_id INTEGER,
        task_number INTEGER,
        condition TEXT,
        solution TEXT,
        answer TEXT,
        FOREIGN KEY (subject_id) REFERENCES subjects (id)
    )
    ''')
    cursor.execute("SELECT COUNT(*) FROM subjects")
    if cursor.fetchone()[0] == 0:
        subjects = [
            ("Математика", "ОГЭ"),
            ("Физика", "ОГЭ"),
            ("Информатика", "ОГЭ"),
            ("Математика", "ЕГЭ"),
            ("Физика", "ЕГЭ"),
            ("Информатика", "ЕГЭ"),
        ]
        cursor.executemany("INSERT INTO subjects (name, exam_type) VALUES (?, ?)", subjects)
        conn.commit()
    conn.close()

init_db()

def get_subjects(exam_type):
    conn = sqlite3.connect('bot_database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM subjects WHERE exam_type = ?", (exam_type,))
    subjects = cursor.fetchall()
    conn.close()
    return subjects

# --- Клавиатуры ---
main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="ОГЭ"), KeyboardButton(text="ЕГЭ")]
    ],
    resize_keyboard=True
)

def subjects_keyboard(exam_type):
    keyboard = []
    subjects = get_subjects(exam_type)
    for subject_id, name in subjects:
        keyboard.append([KeyboardButton(text=name)])
    keyboard.append([KeyboardButton(text="🔙 В главное меню")])
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "Привет! Я бот для подготовки к ОГЭ и ЕГЭ. Выбери уровень:",
        reply_markup=main_menu
    )

@dp.message(lambda message: message.text == "ОГЭ")
async def ogse(message: types.Message):
    await message.answer(
        "Выбери предмет:",
        reply_markup=subjects_keyboard("ОГЭ")
    )

@dp.message(lambda message: message.text == "ЕГЭ")
async def ege(message: types.Message):
    await message.answer(
        "Выбери предмет:",
        reply_markup=subjects_keyboard("ЕГЭ")
    )

@dp.message(lambda message: message.text == "🔙 В главное меню")
async def back_to_main(message: types.Message):
    await message.answer(
        "Возвращаемся в главное меню:",
        reply_markup=main_menu
    )

@dp.message()
async def handle_subject_selection(message: types.Message):
    await message.answer(
        f"Вы выбрали предмет: {message.text}. Скоро здесь появятся задания.",
        reply_markup=subjects_keyboard("ОГЭ" if message.text not in ["ЕГЭ", "ОГЭ"] else "ОГЭ")
    )

async def main():
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    # Запускаем Flask в отдельном потоке
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    # Запускаем бота
    asyncio.run(main())