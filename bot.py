from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.filters import Command
import asyncio

TOKEN = "8943162754:AAE4-orBjLErOKcNeYfrlGFXOvYB72G8f0M"

# Используем зеркало Telegram Bot API (стабильное, работает из России)
bot = Bot(token=TOKEN, base_url="https://telegram-bot-api.mia.ec/bot")
dp = Dispatcher()

# Клавиатура главного меню
main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="ОГЭ"), KeyboardButton(text="ЕГЭ")]
    ],
    resize_keyboard=True
)

@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "Привет! Я бот для подготовки к ОГЭ и ЕГЭ. Выбери уровень:",
        reply_markup=main_menu
    )

@dp.message(lambda message: message.text == "ОГЭ")
async def ogse(message: types.Message):
    await message.answer(
        "Вы выбрали ОГЭ. Скоро здесь появится выбор предметов.",
        reply_markup=main_menu
    )

@dp.message(lambda message: message.text == "ЕГЭ")
async def ege(message: types.Message):
    await message.answer(
        "Вы выбрали ЕГЭ. Скоро здесь появится выбор предметов.",
        reply_markup=main_menu
    )

async def main():
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())