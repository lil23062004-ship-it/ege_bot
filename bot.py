from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import asyncio
import os
import sqlite3
import random
import re

TOKEN = os.getenv("token") or "8943162754:AAE4-orBjLErOKcNeYfrlGFXOvYB72G8f0M"

storage = MemoryStorage()
bot = Bot(token=TOKEN, base_url="https://telegram-bot-api.mia.ec/bot")
dp = Dispatcher(storage=storage)

# --- Состояния ---
class Form(StatesGroup):
    MAIN = State()
    SUBJECT = State()
    TASK_TYPE = State()
    SUBTASK = State()
    TRAINING = State()
    SOLVING = State()  # режим решения

# --- База данных ---
def init_db():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY, name TEXT, exam_type TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS task_types (
        id INTEGER PRIMARY KEY, subject_id INTEGER, number INTEGER, description TEXT,
        FOREIGN KEY(subject_id) REFERENCES subjects(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS subtask_types (
        id INTEGER PRIMARY KEY, task_type_id INTEGER, name TEXT,
        FOREIGN KEY(task_type_id) REFERENCES task_types(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY, subtask_type_id INTEGER, 
        condition TEXT, solution TEXT, answer TEXT, theory TEXT, video_url TEXT,
        FOREIGN KEY(subtask_type_id) REFERENCES subtask_types(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS user_progress (
        user_id INTEGER, task_id INTEGER, 
        solved BOOLEAN DEFAULT 0, correct BOOLEAN DEFAULT 0, attempts INTEGER DEFAULT 0,
        PRIMARY KEY (user_id, task_id))''')

    c.execute("SELECT COUNT(*) FROM subjects")
    if c.fetchone()[0] == 0:
        # ... (заполнение предметов, номеров, подтипов — как в предыдущей версии)
        # Я сокращу для краткости, но полный код мы вставим в финальный файл
        pass
    conn.close()

init_db()

# --- Функции БД (дополненные) ---
def get_task_data(task_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT condition, solution, answer, theory, video_url FROM tasks WHERE id=?", (task_id,))
    row = c.fetchone()
    conn.close()
    return row

def get_user_progress(user_id, task_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT solved, correct, attempts FROM user_progress WHERE user_id=? AND task_id=?", (user_id, task_id))
    row = c.fetchone()
    conn.close()
    return row

def update_user_progress(user_id, task_id, correct=False):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT attempts FROM user_progress WHERE user_id=? AND task_id=?", (user_id, task_id))
    row = c.fetchone()
    if row:
        attempts = row[0] + 1
        c.execute("UPDATE user_progress SET solved=1, correct=?, attempts=? WHERE user_id=? AND task_id=?", 
                  (1 if correct else 0, attempts, user_id, task_id))
    else:
        c.execute("INSERT INTO user_progress (user_id, task_id, solved, correct, attempts) VALUES (?, ?, 1, ?, 1)",
                  (user_id, task_id, 1 if correct else 0))
    conn.commit()
    conn.close()

# --- Клавиатуры ---
# (основные клавиатуры остаются как в предыдущей версии)

def training_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📚 Теория", callback_data="theory")],
        [InlineKeyboardButton(text="✏️ Решать", callback_data="solve")],
        [InlineKeyboardButton(text="🎥 Видеоразбор", callback_data="video")],
        [InlineKeyboardButton(text="🔄 Ещё такое же", callback_data="more")],
        [InlineKeyboardButton(text="🔙 Назад к заданиям", callback_data="back_to_task_types")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])

def after_solve_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Ещё такое же", callback_data="more")],
        [InlineKeyboardButton(text="📖 Показать решение", callback_data="solution")],
        [InlineKeyboardButton(text="🎥 Видеоразбор", callback_data="video")],
        [InlineKeyboardButton(text="🔙 Назад к заданиям", callback_data="back_to_task_types")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])

# --- Обработчики ---

# (обработчики навигации остаются как в предыдущей версии — я их опускаю для краткости, но они есть в финальном коде)

@dp.callback_query(lambda c: c.data in ["theory", "solve", "video", "more", "back_to_task_types", "main_menu", "solution"])
async def handle_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    task_id = data.get('current_task_id')
    subtask_id = data.get('subtask_type_id')

    if callback.data == "theory":
        task_data = get_task_data(task_id)
        if task_data and task_data[3]:
            await callback.message.answer(f"📚 Теория:\n{task_data[3]}")
        else:
            await callback.message.answer("Теория по этому заданию пока не добавлена.")

    elif callback.data == "video":
        task_data = get_task_data(task_id)
        if task_data and task_data[4]:
            await callback.message.answer(f"🎥 Видеоразбор:\n{task_data[4]}")
        else:
            await callback.message.answer("Видеоразбор по этому заданию пока не добавлен.")

    elif callback.data == "solve":
        await state.set_state(Form.SOLVING)
        await callback.message.answer("✏️ Введите ваш ответ:")

    elif callback.data == "solution":
        task_data = get_task_data(task_id)
        if task_data:
            await callback.message.answer(f"📖 Решение:\n{task_data[1]}")
        else:
            await callback.message.answer("Решение не найдено.")

    elif callback.data == "more":
        if task_id:
            update_user_progress(callback.from_user.id, task_id, False)  # отмечаем как решённое (неважно как)
        if subtask_id:
            await show_task(callback.message, state, subtask_id)

    elif callback.data == "back_to_task_types":
        # ... (логика возврата к выбору заданий)
        pass

    elif callback.data == "main_menu":
        await state.set_state(Form.MAIN)
        await callback.message.answer("Главное меню:", reply_markup=main_keyboard())

@dp.message(StateFilter(Form.SOLVING))
async def handle_solve(message: types.Message, state: FSMContext):
    data = await state.get_data()
    task_id = data.get('current_task_id')
    task_data = get_task_data(task_id)
    if not task_data:
        await message.answer("Ошибка: задание не найдено.")
        return
    correct_answer = task_data[2]  # ответ из базы
    user_answer = message.text.strip()
    # Простое сравнение (можно усложнить: привести к числу, учесть погрешность)
    is_correct = user_answer.lower() == correct_answer.lower()
    update_user_progress(message.from_user.id, task_id, is_correct)
    if is_correct:
        await message.answer("✅ Верно! +1 балл 🎉")
    else:
        await message.answer(f"❌ Неверно. Правильный ответ: {correct_answer}")
    await state.set_state(Form.TRAINING)
    await message.answer("Что дальше?", reply_markup=after_solve_keyboard())

async def show_task(message: types.Message, state: FSMContext, subtask_type_id=None):
    # ... (та же логика, что в предыдущей версии)
    # В конце вызываем:
    await message.answer("📝", reply_markup=ReplyKeyboardRemove())
    text = f"📝 Задание:\n{condition}"
    await message.answer(text, reply_markup=training_keyboard())