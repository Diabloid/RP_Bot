import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from config import BOT_TOKEN
from handlers import router  # Импортируем роутер с нашими командами

async def set_main_menu(bot: Bot):
    commands = [
        BotCommand(command="start", description="Запуск / Проверка статуса"),
        BotCommand(command="hero", description="📊 Статус персонажа"),
        BotCommand(command="village", description="🏘 Статус поселения"),
        BotCommand(command="undo", description="⏪ Отменить последний ход"),
        BotCommand(command="reset", description="🔄 Сбросить игру (Новая жизнь)"),
        BotCommand(command="world", description="🌐 Сменить папку мира")
    ]
    await bot.set_my_commands(commands)

async def main():
    # Проверка наличия токена
    if not BOT_TOKEN:
        print("ОШИБКА: Нет BOT_TOKEN в .env")
        exit()

    # Настройка бота
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    
    # Подключаем наши обработчики (handlers.py)
    dp.include_router(router)

    await set_main_menu(bot)

    print("✅ Бот TextRolePlay успешно запущен (Модульная версия)!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен.")