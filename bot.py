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
    SOLVING = State()

# --- База данных: полная структура для математики ОГЭ ---
def init_db():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    
    # Таблицы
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

    # Добавляем предметы, если их нет
    c.execute("SELECT COUNT(*) FROM subjects")
    if c.fetchone()[0] == 0:
        subjects = [
            (1, "Математика", "ОГЭ"), (2, "Физика", "ОГЭ"), (3, "Информатика", "ОГЭ"),
            (4, "Математика", "ЕГЭ"), (5, "Физика", "ЕГЭ"), (6, "Информатика", "ЕГЭ")
        ]
        c.executemany("INSERT INTO subjects (id, name, exam_type) VALUES (?, ?, ?)", subjects)

    # Проверяем, есть ли задания для математики ОГЭ (subject_id=1)
    c.execute("SELECT COUNT(*) FROM tasks WHERE subtask_type_id IN (SELECT id FROM subtask_types WHERE task_type_id IN (SELECT id FROM task_types WHERE subject_id=1))")
    if c.fetchone()[0] == 0:
        # Создаём все 25 номеров для математики ОГЭ
        task_descriptions = [
            (1, "Числа и вычисления"),
            (2, "Степени и корни"),
            (3, "Уравнения"),
            (4, "Системы уравнений"),
            (5, "Прогрессии"),
            (6, "Преобразование выражений"),
            (7, "Функции"),
            (8, "Статистика"),
            (9, "Текстовые задачи"),
            (10, "Геометрия: треугольники"),
            (11, "Геометрия: окружность"),
            (12, "Геометрия: четырёхугольники"),
            (13, "Геометрия: площади"),
            (14, "Геометрия: векторы"),
            (15, "Неравенства"),
            (16, "Сложные вычисления"),
            (17, "Проценты"),
            (18, "Смеси"),
            (19, "Работа"),
            (20, "Движение"),
            (21, "Прогрессии (практика)"),
            (22, "Параметры"),
            (23, "Построения"),
            (24, "Доказательства"),
            (25, "Комбинированные")
        ]
        for num, desc in task_descriptions:
            c.execute("INSERT INTO task_types (subject_id, number, description) VALUES (?, ?, ?)", (1, num, desc))
        
        # Для каждого номера создаём подтип "Основной"
        c.execute("SELECT id FROM task_types WHERE subject_id=1")
        task_ids = c.fetchall()
        for tid in task_ids:
            tid = tid[0]
            c.execute("INSERT INTO subtask_types (task_type_id, name) VALUES (?, ?)", (tid, "Основной"))
        
        # Для каждого подтипа создаём тестовое задание
        c.execute("SELECT id FROM subtask_types")
        subtask_ids = c.fetchall()
        for sid in subtask_ids:
            sid = sid[0]
            c.execute("INSERT INTO tasks (subtask_type_id, condition, solution, answer, theory, video_url) VALUES (?, ?, ?, ?, ?, ?)",
                      (sid, 
                       f"Условие задания (заглушка) для подтипа {sid}", 
                       "Решение: подставьте значения...", 
                       "42", 
                       "Теория по теме", 
                       "https://youtu.be/example"))
        conn.commit()
    conn.close()

init_db()

# --- Функции БД ---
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
    c.execute("SELECT id, number, description FROM task_types WHERE subject_id = ? ORDER BY number", (subject_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_subtask_types(task_type_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT id, name FROM subtask_types WHERE task_type_id = ?", (task_type_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_tasks_by_subtask(subtask_type_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT id, condition, solution, answer, theory, video_url FROM tasks WHERE subtask_type_id = ?", (subtask_type_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_task_data(task_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT condition, solution, answer, theory, video_url FROM tasks WHERE id=?", (task_id,))
    row = c.fetchone()
    conn.close()
    return row

def get_unsolved_tasks(user_id, subtask_type_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute('''SELECT t.id FROM tasks t
                 LEFT JOIN user_progress p ON t.id = p.task_id AND p.user_id = ?
                 WHERE t.subtask_type_id = ? AND (p.solved IS NULL OR p.solved = 0)''', (user_id, subtask_type_id))
    rows = c.fetchall()
    conn.close()
    return [row[0] for row in rows]

def mark_solved(user_id, task_id, correct=False):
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

def subtask_types_keyboard(task_type_id):
    kb = []
    for st_id, name in get_subtask_types(task_type_id):
        kb.append([KeyboardButton(text=name)])
    kb.append([KeyboardButton(text="🔙 Назад к заданиям")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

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
    subtasks = get_subtask_types(task_type_id)
    if len(subtasks) == 1:
        subtask_id = subtasks[0][0]
        await state.update_data(subtask_type_id=subtask_id)
        await state.set_state(Form.TRAINING)
        await show_task(message, state, subtask_id)
    else:
        await state.set_state(Form.SUBTASK)
        await message.answer("Выбери подтип задания:", reply_markup=subtask_types_keyboard(task_type_id))

@dp.message(StateFilter(Form.SUBTASK))
async def handle_subtask(message: types.Message, state: FSMContext):
    if message.text == "🔙 Назад к заданиям":
        data = await state.get_data()
        subject_id = data.get('subject_id')
        await state.set_state(Form.TASK_TYPE)
        await message.answer("Выбери номер задания:", reply_markup=task_types_keyboard(subject_id))
        return
    if message.text == "🔙 Главное меню":
        await state.set_state(Form.MAIN)
        await message.answer("Главное меню:", reply_markup=main_keyboard())
        return
    data = await state.get_data()
    task_type_id = data.get('task_type_id')
    subtasks = get_subtask_types(task_type_id)
    selected = None
    for st_id, name in subtasks:
        if name == message.text:
            selected = st_id
            break
    if not selected:
        await message.answer("Выбери подтип из списка кнопками.")
        return
    await state.update_data(subtask_type_id=selected)
    await state.set_state(Form.TRAINING)
    await show_task(message, state, selected)

async def show_task(message: types.Message, state: FSMContext, subtask_type_id=None):
    if subtask_type_id is None:
        data = await state.get_data()
        subtask_type_id = data.get('subtask_type_id')
    user_id = message.from_user.id
    unsolved = get_unsolved_tasks(user_id, subtask_type_id)
    if unsolved:
        task_id = random.choice(unsolved)
    else:
        tasks = get_tasks_by_subtask(subtask_type_id)
        if not tasks:
            await message.answer("Заданий этого типа пока нет. Выбери другое задание.")
            return
        task_id = random.choice(tasks)[0]
        await message.answer("✅ Ты решил все задания этого подтипа! Повторяем пройденное.")
    task_data = get_task_data(task_id)
    if not task_data:
        await message.answer("Задание не найдено.")
        return
    condition, solution, answer, theory, video_url = task_data
    await state.update_data(current_task_id=task_id, current_solution=solution, current_theory=theory, current_video=video_url, current_answer=answer)
    await message.answer("📝", reply_markup=ReplyKeyboardRemove())
    text = f"📝 Задание:\n{condition}"
    await message.answer(text, reply_markup=training_keyboard())

@dp.message(StateFilter(Form.TRAINING))
async def handle_training_text(message: types.Message, state: FSMContext):
    if message.text == "🔙 Главное меню":
        await state.set_state(Form.MAIN)
        await message.answer("Главное меню:", reply_markup=main_keyboard())
    else:
        await message.answer("Используйте кнопки под сообщением.")

@dp.callback_query(lambda c: c.data in ["theory", "solve", "video", "more", "back_to_task_types", "main_menu", "solution"])
async def handle_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    task_id = data.get('current_task_id')
    subtask_id = data.get('subtask_type_id')

    if callback.data == "theory":
        theory = data.get('current_theory')
        if theory:
            await callback.message.answer(f"📚 Теория:\n{theory}")
        else:
            await callback.message.answer("Теория по этому заданию пока не добавлена.")

    elif callback.data == "video":
        video = data.get('current_video')
        if video:
            await callback.message.answer(f"🎥 Видеоразбор:\n{video}")
        else:
            await callback.message.answer("Видеоразбор по этому заданию пока не добавлен.")

    elif callback.data == "solve":
        await state.set_state(Form.SOLVING)
        await callback.message.answer("✏️ Введите ваш ответ:")

    elif callback.data == "solution":
        solution = data.get('current_solution')
        if solution:
            await callback.message.answer(f"📖 Решение:\n{solution}")
        else:
            await callback.message.answer("Решение не найдено.")

    elif callback.data == "more":
        if task_id:
            mark_solved(callback.from_user.id, task_id, False)
        if subtask_id:
            await show_task(callback.message, state, subtask_id)

    elif callback.data == "back_to_task_types":
        task_type_id = data.get('task_type_id')
        subject_id = data.get('subject_id')
        subtasks = get_subtask_types(task_type_id)
        if len(subtasks) == 1:
            await state.set_state(Form.TASK_TYPE)
            await callback.message.answer("Выбери номер задания:", reply_markup=task_types_keyboard(subject_id))
        else:
            await state.set_state(Form.SUBTASK)
            await callback.message.answer("Выбери подтип задания:", reply_markup=subtask_types_keyboard(task_type_id))

    elif callback.data == "main_menu":
        await state.set_state(Form.MAIN)
        await callback.message.answer("Главное меню:", reply_markup=main_keyboard())

@dp.message(StateFilter(Form.SOLVING))
async def handle_solve(message: types.Message, state: FSMContext):
    data = await state.get_data()
    task_id = data.get('current_task_id')
    correct_answer = data.get('current_answer')
    user_answer = message.text.strip()
    is_correct = user_answer.lower() == correct_answer.lower()
    mark_solved(message.from_user.id, task_id, is_correct)
    if is_correct:
        await message.answer("✅ Верно! +1 балл 🎉")
    else:
        await message.answer(f"❌ Неверно. Правильный ответ: {correct_answer}")
    await state.set_state(Form.TRAINING)
    await message.answer("Что дальше?", reply_markup=after_solve_keyboard())

async def main():
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())