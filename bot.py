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

TOKEN = os.getenv("token") or "ВАШ_ТОКЕН"

storage = MemoryStorage()
bot = Bot(token=TOKEN, base_url="https://telegram-bot-api.mia.ec/bot")
dp = Dispatcher(storage=storage)

class Form(StatesGroup):
    MAIN = State()
    SUBJECT = State()
    TASK_TYPE = State()
    TRAINING = State()

def init_db():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY, name TEXT, exam_type TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS task_types (
        id INTEGER PRIMARY KEY, subject_id INTEGER, number INTEGER, description TEXT,
        FOREIGN KEY(subject_id) REFERENCES subjects(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY, task_type_id INTEGER, condition TEXT, solution TEXT, answer TEXT, theory TEXT,
        FOREIGN KEY(task_type_id) REFERENCES task_types(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS user_progress (
        user_id INTEGER, task_id INTEGER, solved BOOLEAN DEFAULT 0,
        PRIMARY KEY (user_id, task_id))''')
    c.execute("SELECT COUNT(*) FROM subjects")
    if c.fetchone()[0] == 0:
        subjects = [
            (1, "Математика", "ОГЭ"), (2, "Физика", "ОГЭ"), (3, "Информатика", "ОГЭ"),
            (4, "Математика", "ЕГЭ"), (5, "Физика", "ЕГЭ"), (6, "Информатика", "ЕГЭ")
        ]
        c.executemany("INSERT INTO subjects (id, name, exam_type) VALUES (?, ?, ?)", subjects)
        task_types = [
            (1, 1, 1, "Числа и вычисления"),
            (2, 1, 2, "Алгебраические выражения"),
            (3, 1, 3, "Уравнения и неравенства")
        ]
        c.executemany("INSERT INTO task_types (id, subject_id, number, description) VALUES (?, ?, ?, ?)", task_types)
        tasks = [
            (1, 1, "Условие задания 1 (заглушка)", "Решение задания 1", "Ответ 1", "Теория к заданию 1"),
            (2, 2, "Условие задания 2 (заглушка)", "Решение задания 2", "Ответ 2", "Теория к заданию 2"),
            (3, 3, "Условие задания 3 (заглушка)", "Решение задания 3", "Ответ 3", "Теория к заданию 3")
        ]
        c.executemany("INSERT INTO tasks (id, task_type_id, condition, solution, answer, theory) VALUES (?, ?, ?, ?, ?, ?)", tasks)
        conn.commit()
    conn.close()

init_db()

def get_subjects(exam_type):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT id, name FROM subjects WHERE exam_type = ?", (exam_type,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_task_types(subject_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT id, number, description FROM task_types WHERE subject_id = ?", (subject_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_task_by_type(task_type_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT id, condition, solution, answer, theory FROM tasks WHERE task_type_id = ?", (task_type_id,))
    row = c.fetchone()
    conn.close()
    return row

def get_unsolved_tasks(user_id, task_type_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute('''SELECT t.id FROM tasks t
                 LEFT JOIN user_progress p ON t.id = p.task_id AND p.user_id = ?
                 WHERE t.task_type_id = ? AND (p.solved IS NULL OR p.solved = 0)''', (user_id, task_type_id))
    rows = c.fetchall()
    conn.close()
    return [row[0] for row in rows]

def mark_solved(user_id, task_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO user_progress (user_id, task_id, solved) VALUES (?, ?, 1)", (user_id, task_id))
    conn.commit()
    conn.close()

def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="ОГЭ"), KeyboardButton(text="ЕГЭ")]],
        resize_keyboard=True
    )

def subjects_keyboard(exam_type):
    kb = []
    for subj_id, name in get_subjects(exam_type):
        kb.append([KeyboardButton(text=name)])
    kb.append([KeyboardButton(text="🔙 Главное меню")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def task_types_keyboard(subject_id):
    kb = []
    for tt_id, num, desc in get_task_types(subject_id):
        kb.append([KeyboardButton(text=f"Задание {num}")])
    kb.append([KeyboardButton(text="🔙 Назад к предметам")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def training_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📖 Решение", callback_data="solution")],
        [InlineKeyboardButton(text="📚 Теория", callback_data="theory")],
        [InlineKeyboardButton(text="🔄 Ещё такое же", callback_data="more")],
        [InlineKeyboardButton(text="🔙 Назад к заданиям", callback_data="back_types")]
    ])

@dp.message(Command("start"))
async def start_cmd(message: types.Message, state: FSMContext):
    await state.set_state(Form.MAIN)
    await message.answer(
        "Привет! Я бот для подготовки к ОГЭ и ЕГЭ.\nВыбери уровень:",
        reply_markup=main_keyboard()
    )

@dp.message(StateFilter(Form.MAIN), lambda m: m.text in ["ОГЭ", "ЕГЭ"])
async def handle_main(message: types.Message, state: FSMContext):
    await state.update_data(exam_type=message.text)
    await state.set_state(Form.SUBJECT)
    await message.answer(
        f"Вы выбрали {message.text}. Теперь выбери предмет:",
        reply_markup=subjects_keyboard(message.text)
    )

@dp.message(StateFilter(Form.MAIN), lambda m: m.text == "🔙 Главное меню")
async def back_to_main_from_any(message: types.Message, state: FSMContext):
    await state.set_state(Form.MAIN)
    await message.answer("Главное меню:", reply_markup=main_keyboard())

@dp.message(StateFilter(Form.SUBJECT))
async def handle_subject(message: types.Message, state: FSMContext):
    if message.text == "🔙 Главное меню":
        await state.set_state(Form.MAIN)
        await message.answer("Главное меню:", reply_markup=main_keyboard())
        return
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    data = await state.get_data()
    exam_type = data.get('exam_type')
    c.execute("SELECT id, name FROM subjects WHERE name = ? AND exam_type = ?", (message.text, exam_type))
    row = c.fetchone()
    conn.close()
    if not row:
        await message.answer("Такого предмета нет. Выбери из списка ниже.", reply_markup=subjects_keyboard(exam_type))
        return
    subject_id = row[0]
    await state.update_data(subject_id=subject_id)
    await state.set_state(Form.TASK_TYPE)
    await message.answer(
        f"Предмет: {message.text}. Теперь выбери номер задания:",
        reply_markup=task_types_keyboard(subject_id)
    )

@dp.message(StateFilter(Form.TASK_TYPE))
async def handle_task_type(message: types.Message, state: FSMContext):
    if message.text == "🔙 Назад к предметам":
        data = await state.get_data()
        exam_type = data.get('exam_type')
        await state.set_state(Form.SUBJECT)
        await message.answer("Выбери предмет:", reply_markup=subjects_keyboard(exam_type))
        return
    if message.text == "🔙 Главное меню":
        await state.set_state(Form.MAIN)
        await message.answer("Главное меню:", reply_markup=main_keyboard())
        return
    try:
        num = int(message.text.split()[1])
    except:
        await message.answer("Выбери задание из списка кнопками.")
        return
    data = await state.get_data()
    subject_id = data.get('subject_id')
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT id FROM task_types WHERE subject_id = ? AND number = ?", (subject_id, num))
    row = c.fetchone()
    conn.close()
    if not row:
        await message.answer("Такого задания нет. Выбери из списка.")
        return
    task_type_id = row[0]
    await state.update_data(task_type_id=task_type_id)
    await state.set_state(Form.TRAINING)
    await show_task(message, state, task_type_id)

async def show_task(message: types.Message, state: FSMContext, task_type_id=None):
    if task_type_id is None:
        data = await state.get_data()
        task_type_id = data.get('task_type_id')
    user_id = message.from_user.id
    unsolved = get_unsolved_tasks(user_id, task_type_id)
    if unsolved:
        task_id = random.choice(unsolved)
    else:
        conn = sqlite3.connect('bot_database.db')
        c = conn.cursor()
        c.execute("SELECT id FROM tasks WHERE task_type_id = ?", (task_type_id,))
        rows = c.fetchall()
        conn.close()
        if not rows:
            await message.answer("Заданий этого типа пока нет. Выбери другое задание.")
            return
        task_id = random.choice(rows)[0]
        await message.answer("✅ Ты решил все задания этого типа! Повторяем пройденное.")
    task = get_task_by_type(task_type_id)
    if not task:
        await message.answer("Задание не найдено.")
        return
    task_id_db, condition, solution, answer, theory = task
    await state.update_data(current_task_id=task_id_db, current_solution=solution, current_theory=theory)
    # Удаляем старую Reply-клавиатуру
    await message.answer("📝", reply_markup=ReplyKeyboardRemove())
    # Отправляем задание с инлайн-кнопками
    text = f"📝 Задание:\n{condition}"
    await message.answer(text, reply_markup=training_keyboard())

@dp.message(StateFilter(Form.TRAINING))
async def handle_training_text(message: types.Message, state: FSMContext):
    if message.text == "🔙 Назад к предметам":
        data = await state.get_data()
        exam_type = data.get('exam_type')
        await state.set_state(Form.SUBJECT)
        await message.answer("Выбери предмет:", reply_markup=subjects_keyboard(exam_type))
    elif message.text == "🔙 Главное меню":
        await state.set_state(Form.MAIN)
        await message.answer("Главное меню:", reply_markup=main_keyboard())
    else:
        await message.answer("Используйте кнопки под сообщением.")

@dp.callback_query(lambda c: c.data in ["solution", "theory", "more", "back_types"])
async def handle_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    if callback.data == "solution":
        sol = data.get('current_solution', 'Решение не найдено.')
        await callback.message.answer(f"📖 Решение:\n{sol}")
    elif callback.data == "theory":
        th = data.get('current_theory', 'Теория не найдена.')
        await callback.message.answer(f"📚 Теория:\n{th}")
    elif callback.data == "more":
        task_id = data.get('current_task_id')
        if task_id:
            mark_solved(callback.from_user.id, task_id)
        await show_task(callback.message, state)
    elif callback.data == "back_types":
        await state.set_state(Form.TASK_TYPE)
        subject_id = data.get('subject_id')
        await callback.message.answer("Выбери номер задания:", reply_markup=task_types_keyboard(subject_id))

async def main():
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())