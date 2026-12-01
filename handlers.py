from aiogram import Router, types
from aiogram.filters import Command, CommandStart, CommandObject
from aiogram import F
import storage
import ai_engine
import logging
import config
import os

# Создаем роутер
router = Router()

@router.message(CommandStart())
async def cmd_start(message: types.Message):
    current_world = config.get_current_world()
    await message.answer(
        f"Система инициализирована. Мир: {current_world}.\n"
    )

@router.message(Command("undo"))
async def cmd_undo(message: types.Message):
    success = storage.restore_backup()
    if success:
        history = storage.load_json(config.get_hist_file())
        last_reply = history[-1]['bot'] if history else "Начало."
        await message.answer(
            f"⌛ **ВРЕМЯ ОТМОТАНО.**\nПоследнее, что помнит мир:\n_{last_reply}_"
        )
    else:
        await message.answer("Ошибка: Нет точки восстановления.")

@router.message(Command("reset"))
async def cmd_reset(message: types.Message):
    success = storage.reset_game_files()
    if success:
        status_msg = await message.answer("🔄 **МИР ПЕРЕРОЖДЕН.**")
        try:
            # ИСПРАВЛЕНИЕ: Читаем текст из файла, а не просто берем путь
            reset_file_path = config.get_reset_file()
            
            # Если у тебя load_file_content принимает полный путь:
            with open(reset_file_path, 'r', encoding='utf-8') as f:
                start_trigger = f.read()
            
            from ai_engine import generate_rpg_response
            response = await generate_rpg_response(start_trigger)

            await message.answer(response['reply'])
            await status_msg.delete()
        except Exception as e:
            logging.error(f"Ошибка при автоматическом старте: {e}")
            await message.answer("Мир сброшен, но не удалось прочитать reset.md.")
    else:
        await message.answer("❌ Ошибка: Не найден файл шаблона!")

@router.message(Command("world"))
async def switch_world(message: types.Message, command: CommandObject):
    new_world = command.args
    if not new_world:
        await message.answer("⚠️ Укажите мир: `/world fallout` или `/world arkanum`")
        return

    world_path = os.path.join(config.WORLDS_BASE_DIR, str(new_world))
    
    if os.path.exists(world_path):
        config.set_current_world(new_world)
        
        # Проверяем, есть ли уже сохранения в этом мире
        if os.path.exists(config.get_char_file()):
            await message.answer(
                f"🌐 **Мир изменен на: {new_world.upper()}**\n"
                f"♻️ Сохранения найдены. Можешь продолжать игру!"
            )
        else:
            await message.answer(
                f"🌐 **Мир изменен на: {new_world.upper()}**\n"
                f"✨ Это новый мир. Напиши /reset, чтобы инициализировать персонажа."
            )
    else:
        await message.answer(f"❌ Папка мира `{new_world}` не найдена.")

@router.message(Command("hero"))
async def cmd_hero(message: types.Message):
    char_data = storage.load_json(config.get_char_file())
    if not isinstance(char_data, dict):
        await message.answer("⚠️ Файл персонажа пуст или имеет неверный формат.")
        return
    
    pd = char_data.get("personal_data", {})
    stats = char_data.get("stats", {})
    mag = stats.get("magucules", {})
    
    text = f"👤 **Имя:** {pd.get('name_current', 'Неизвестно')}\n"
    text += f"🧬 **Раса:** {pd.get('race', 'Неизвестно')} | 🎖 **Ранг:** {pd.get('rank', 'Нет')}\n"
    text += f"⚡️ **EP:** {stats.get('ep', 0)}\n"
    text += f"💧 **Магикулы:** {mag.get('current', 0)} / {mag.get('max', 0)}\n\n"
    
    stomach = char_data.get("inventory_stomach", [])
    text += f"🎒 **В Желудке:** {len(stomach)} уникальных позиций\n"
    
    skills = char_data.get("skills", {})
    total_skills = sum(len(v) for v in skills.values() if isinstance(v, list))
    text += f"⚔️ **Навыков:** {total_skills}\n"
    
    await message.answer(text, parse_mode="Markdown")

@router.message(Command("village"))
async def cmd_village(message: types.Message):
    set_data = storage.load_json(config.get_settlement_file())
    if not isinstance(set_data, dict):
        await message.answer("⚠️ Поселение еще не основано или файл пуст.")
        return
        
    bi = set_data.get("basic_info", {})
    demo = set_data.get("demographics", {})
    eco = set_data.get("economy", {})
    treasury = eco.get("treasury", {})
    
    text = f"🏘 **Поселение:** {bi.get('name', 'Без названия')}\n"
    text += f"📊 **Статус:** {bi.get('status', 'Неизвестно')}\n"
    text += f"👥 **Население:** {demo.get('population_total', 0)}\n\n"
    
    races = demo.get('races', [])
    if races:
        text += "🧬 **Состав рас:**\n"
        for r in races:
            text += f" ├ {r.get('name')}: {r.get('count')}\n"
    
    text += f"\n💰 **Казна:**\n 🥇 Платина: {treasury.get('platinum',0)} | 🟡 Золото: {treasury.get('gold',0)}\n"
    text += f" ⚪️ Серебро: {treasury.get('silver',0)} | 🟤 Медь: {treasury.get('copper',0)}\n"
    
    buildings = set_data.get("infrastructure", {}).get("buildings_total", 0)
    text += f"\n🏗 **Построек:** {buildings}"
    
    await message.answer(text, parse_mode="Markdown")

@router.message(F.text & ~F.text.startswith("/"))
async def handle_message(message: types.Message):
    user_text = message.text
    
    if message.bot:
        await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")

    ai_result = await ai_engine.generate_rpg_response(user_text)
    
    reply_text = ai_result.get("reply", "Ошибка получения ответа.")
    
    # Отправляем без Markdown, чтобы не ломалось об спецсимволы
    await message.answer(reply_text)