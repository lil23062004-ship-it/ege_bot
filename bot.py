from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from flask import Flask
import asyncio
import os
import sqlite3
import random
import threading

# ===== ТОКЕН =====
TOKEN = os.getenv("token") or "8943162754:AAE4-orBjLErOKcNeYfrlGFXOvYB72G8f0M"

# ===== Flask для Render =====
app = Flask(__name__)

@app.route('/')
@app.route('/health')
def health():
    return "OK", 200

def run_flask():
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8080)))

# ===== Инициализация бота =====
storage = MemoryStorage()
bot = Bot(token=TOKEN, base_url="https://telegram-bot-api.mia.ec/bot")
dp = Dispatcher(storage=storage)

# ===== Состояния FSM =====
class Form(StatesGroup):
    MAIN = State()
    SUBJECT = State()
    TASK_TYPE = State()
    SUBTASK = State()
    TRAINING = State()
    SOLVING = State()

# ===== База данных (обновлённая структура) =====
def init_db():
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    
    # Таблицы (без изменений)
    c.execute('''CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY, name TEXT, exam_type TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS task_types (
        id INTEGER PRIMARY KEY, subject_id INTEGER, number INTEGER, description TEXT, theory TEXT,
        FOREIGN KEY(subject_id) REFERENCES subjects(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS subtask_types (
        id INTEGER PRIMARY KEY, task_type_id INTEGER, name TEXT,
        FOREIGN KEY(task_type_id) REFERENCES task_types(id))''')
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY, subtask_type_id INTEGER, 
        condition TEXT, solution TEXT, answer TEXT, theory TEXT, video_url TEXT, solution_image TEXT,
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
        # --- 1. Группа заданий 1–5 (практико-ориентированные) ---
        # Создаём task_type для группы 1-5 с номером 0
        c.execute("INSERT INTO task_types (subject_id, number, description, theory) VALUES (?, ?, ?, ?)",
                  (1, 0, "Задания 1–5", "Общая теория по практико-ориентированным задачам (чтение текста, таблицы, проценты, схемы)."))
        
        # Получаем id этой группы
        c.execute("SELECT id FROM task_types WHERE subject_id=1 AND number=0")
        group_id = c.fetchone()[0]
        
        # Создаём подтемы для заданий 1–5 (как в вашем списке)
        subtopics_1_5 = [
            "Чтение и интерпретация текста",
            "Работа с таблицами и тарифами",
            "Проценты и доли в реальных задачах",
            "Округление и оценка результата",
            "Работа со схемами/планами (если в варианте)"
        ]
        for name in subtopics_1_5:
            c.execute("INSERT INTO subtask_types (task_type_id, name) VALUES (?, ?)", (group_id, name))
        
        # Добавляем тестовые задания для каждой подтемы (заглушки)
        c.execute("SELECT id FROM subtask_types WHERE task_type_id=?", (group_id,))
        subtask_ids = c.fetchall()
        for sid in subtask_ids:
            sid = sid[0]
            c.execute("INSERT INTO tasks (subtask_type_id, condition, solution, answer, theory, video_url, solution_image) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (sid,
                       f"Условие задания для подтемы {sid} (заглушка). Здесь будет общий текст и вопрос.",
                       "Решение (заглушка)",
                       "42",
                       "Теория по этой подтеме (заглушка)",
                       "https://youtu.be/example",
                       "https://example.com/photo.jpg"))
        
        # --- 2. Отдельные задания 6–25 ---
        # Данные для номеров 6–25 (описание и теория)
        task_data_6_25 = [
            (6, "Числа и вычисления (сложение и вычитание дробей готово)", "Теория по числам и вычислениям"),
            (7, "Числовые неравенства и координатная прямая", "Теория по неравенствам и координатной прямой"),
            (8, "Числа, вычисления и алгебраические выражения", "Теория по алгебраическим выражениям"),
            (9, "Уравнения и системы уравнений", "Теория по уравнениям"),
            (10, "Статистика и вероятность", "Теория по статистике и вероятности"),
            (11, "Графики функций", "Теория по графикам"),
            (12, "Расчёты по формулам", "Теория по формулам"),
            (13, "Неравенства и системы неравенств", "Теория по неравенствам"),
            (14, "Прогрессии", "Теория по прогрессиям"),
            (15, "Треугольники, четырёхугольники, многоугольники", "Теория по геометрии (треугольники и четырёхугольники)"),
            (16, "Окружность, круг и их элементы", "Теория по окружности"),
            (17, "Площади фигур", "Теория по площадям"),
            (18, "Фигуры на квадратной решётке", "Теория по фигурам на решётке"),
            (19, "Анализ геометрических высказываний", "Теория по анализу высказываний"),
            (20, "Алгебраические выражения, уравнения, неравенства (повышенный уровень)", "Теория по алгебре повышенного уровня"),
            (21, "Текстовые задачи", "Теория по текстовым задачам"),
            (22, "Функции и их свойства, графики", "Теория по функциям"),
            (23, "Геометрическая задача на вычисление", "Теория по геометрическим вычислениям"),
            (24, "Геометрическая задача на доказательство", "Теория по геометрическим доказательствам"),
            (25, "Геометрическая задача повышенной сложности", "Теория по геометрии повышенной сложности")
        ]
        for num, desc, theory in task_data_6_25:
            c.execute("INSERT INTO task_types (subject_id, number, description, theory) VALUES (?, ?, ?, ?)",
                      (1, num, desc, theory))
        
        # Для каждого номера 6–25 создаём один подтип "Основной"
        c.execute("SELECT id FROM task_types WHERE subject_id=1 AND number BETWEEN 6 AND 25")
        task_ids_6_25 = c.fetchall()
        for tid in task_ids_6_25:
            tid = tid[0]
            c.execute("INSERT INTO subtask_types (task_type_id, name) VALUES (?, ?)", (tid, "Основной"))
        
        # Для каждого подтипа (6–25) создаём тестовое задание
        c.execute("SELECT id FROM subtask_types WHERE task_type_id IN (SELECT id FROM task_types WHERE subject_id=1 AND number BETWEEN 6 AND 25)")
        subtask_ids_6_25 = c.fetchall()
        for sid in subtask_ids_6_25:
            sid = sid[0]
            c.execute("INSERT INTO tasks (subtask_type_id, condition, solution, answer, theory, video_url, solution_image) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (sid,
                       f"Условие задания для подтипа {sid} (заглушка)",
                       "Решение (заглушка)",
                       "42",
                       "Теория по заданию (заглушка)",
                       "https://youtu.be/example",
                       "https://example.com/photo.jpg"))
        conn.commit()
    conn.close()

init_db()

# ===== Функции БД (без изменений) =====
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
    # Сортируем так, чтобы номер 0 (группа 1-5) шёл первым, затем 6,7,...
    c.execute("SELECT id, number, description, theory FROM task_types WHERE subject_id = ? ORDER BY number", (subject_id,))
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
    c.execute("SELECT id, condition, solution, answer, theory, video_url, solution_image FROM tasks WHERE subtask_type_id = ?", (subtask_type_id,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_task_data(task_id):
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    c.execute("SELECT condition, solution, answer, theory, video_url, solution_image FROM tasks WHERE id=?", (task_id,))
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

# ===== Клавиатуры (без изменений) =====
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
    for tt_id, num, desc, theory in get_task_types(subject_id):
        # Для номера 0 показываем "Задания 1–5"
        if num == 0:
            label = "Задания 1–5"
        else:
            label = f"Задание {num}"
        kb.append([KeyboardButton(text=label)])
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
        [InlineKeyboardButton(text="✏️ Решать", callback_data="solve")],
        [InlineKeyboardButton(text="🎥 Видеоразбор", callback_data="video")],
        [InlineKeyboardButton(text="📷 Решение (фото)", callback_data="solution_image")],
        [InlineKeyboardButton(text="🔄 Ещё такое же", callback_data="more")],
        [InlineKeyboardButton(text="🔙 Назад к темам", callback_data="back_to_subtasks")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])

def after_solve_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Ещё такое же", callback_data="more")],
        [InlineKeyboardButton(text="📖 Показать решение (текст)", callback_data="solution")],
        [InlineKeyboardButton(text="🎥 Видеоразбор", callback_data="video")],
        [InlineKeyboardButton(text="📷 Решение (фото)", callback_data="solution_image")],
        [InlineKeyboardButton(text="🔙 Назад к темам", callback_data="back_to_subtasks")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
    ])

# ===== Обработчики (без изменений) =====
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

    # Определяем, какая кнопка нажата: "Задания 1–5" или "Задание X"
    label = message.text
    conn = sqlite3.connect('bot_database.db')
    c = conn.cursor()
    data = await state.get_data()
    subject_id = data.get('subject_id')

    if label == "Задания 1–5":
        num = 0
    else:
        try:
            num = int(label.split()[1])
        except:
            await message.answer("Выбери задание из списка кнопками.")
            return

    c.execute("SELECT id, theory FROM task_types WHERE subject_id = ? AND number = ?", (subject_id, num))
    row = c.fetchone()
    conn.close()
    if not row:
        await message.answer("Такого задания нет. Выбери из списка.")
        return
    task_type_id, theory = row
    await state.update_data(task_type_id=task_type_id)
    # Показываем теорию по номеру (для группы 1-5 – общая теория)
    if num == 0:
        await message.answer(f"📚 Теория по заданиям 1–5:\n{theory}")
    else:
        await message.answer(f"📚 Теория по заданию {num}:\n{theory}")
    subtasks = get_subtask_types(task_type_id)
    if len(subtasks) == 1:
        subtask_id = subtasks[0][0]
        await state.update_data(subtask_type_id=subtask_id)
        await state.set_state(Form.TRAINING)
        await show_task(message, state, subtask_id)
    else:
        await state.set_state(Form.SUBTASK)
        await message.answer("Выбери подтему:", reply_markup=subtask_types_keyboard(task_type_id))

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
        await message.answer("Выбери подтему из списка кнопками.")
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
    condition, solution, answer, theory, video_url, solution_image = task_data
    await state.update_data(
        current_task_id=task_id,
        current_solution=solution,
        current_theory=theory,
        current_video=video_url,
        current_answer=answer,
        current_solution_image=solution_image
    )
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

@dp.callback_query(lambda c: c.data in ["solve", "video", "solution_image", "more", "back_to_subtasks", "main_menu", "solution"])
async def handle_callback(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    task_id = data.get('current_task_id')
    subtask_id = data.get('subtask_type_id')

    if callback.data == "video":
        video = data.get('current_video')
        if video:
            await callback.message.answer(f"🎥 Видеоразбор:\n{video}")
        else:
            await callback.message.answer("Видеоразбор по этому заданию пока не добавлен.")

    elif callback.data == "solution_image":
        img = data.get('current_solution_image')
        if img:
            await callback.message.answer_photo(photo=img, caption="📷 Решение (фото)")
        else:
            await callback.message.answer("Фото решения пока не добавлено.")

    elif callback.data == "solve":
        await state.set_state(Form.SOLVING)
        await callback.message.answer("✏️ Введите ваш ответ:")

    elif callback.data == "solution":
        solution = data.get('current_solution')
        if solution:
            await callback.message.answer(f"📖 Решение (текст):\n{solution}")
        else:
            await callback.message.answer("Решение не найдено.")

    elif callback.data == "more":
        if task_id:
            mark_solved(callback.from_user.id, task_id, False)
        if subtask_id:
            await show_task(callback.message, state, subtask_id)

    elif callback.data == "back_to_subtasks":
        task_type_id = data.get('task_type_id')
        if task_type_id:
            await state.set_state(Form.SUBTASK)
            await callback.message.answer("Выбери подтему:", reply_markup=subtask_types_keyboard(task_type_id))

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

# ===== Запуск =====
async def main():
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    asyncio.run(main())