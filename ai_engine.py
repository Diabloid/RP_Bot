import json
import logging
from google import genai
import config
import storage

MODEL_NAME = "gemini-4-hydrogen"

SAFETY_SETTINGS = [
    {"type": "harassment", "threshold": "off"},
    {"type": "hate_speech", "threshold": "off"},
    {"type": "sexually_explicit", "threshold": "off"},
    {"type": "dangerous_content", "threshold": "off"},
]

_client = None


def _get_client() -> genai.Client:
    """Лениво создаёт и кэширует клиент Google GenAI."""
    global _client
    if _client is None:
        if not config.GEMINI_API_KEY:
            raise ValueError("Отсутствует GEMINI_API_KEY в .env")
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


async def generate_rpg_response(user_input):
    storage.create_backup()

    # Загружаем данные ЧЕРЕЗ ФУНКЦИИ ГЕТТЕРЫ
    lore_context = storage.load_combined_lore()
    system_role = storage.load_system_role()
    char_sheet = storage.load_json(config.get_char_file())
    settlement_data = storage.load_json(config.get_settlement_file())
    raw_history = storage.load_json(config.get_hist_file())
    history = raw_history if isinstance(raw_history, list) else []

    history_text = ""
    for turn in history:  # Ограничение на последние 2 хода
        history_text += f"Игрок: {turn['user']}\nГМ: {turn['bot']}\n---\n"

    # Динамический промпт
    prompt = f"""
        {system_role}

        ### 1. БАЗА ЗНАНИЙ МИРА
        {lore_context}

        ### 2. ТЕКУЩЕЕ СОСТОЯНИЕ ПЕРСОНАЖА (JSON)
        {json.dumps(char_sheet, ensure_ascii=False)}

        ### 3. СОСТОЯНИЕ ПОСЕЛЕНИЯ (JSON)
        {json.dumps(settlement_data, ensure_ascii=False) if settlement_data else "Поселение еще не основано."}

        ### 4. ИСТОРИЯ СОБЫТИЙ
        {history_text}

        ### 5. ДЕЙСТВИЕ ИГРОКА
        "{user_input}"

        ### 6. ПРАВИЛА ИНТЕРПРЕТАЦИИ ВВОДА ИГРОКА
        Игрок использует специальные маркеры. Учитывай их СТРОГО:
        - "Текст в кавычках" — Внутренние мысли Айвена.
        - *Текст в звездочках* — Физические действия.
        - (Текст в скобках) — Внеигровое (OOC) обращение к ГМ-у или системное уточнение. Отвечай на это прямо, не вплетая в художественный текст сюжета.
        - Обычный текст — Прямая речь.
        """

    try:
        client = _get_client()

        try:
            count_resp = await client.aio.models.count_tokens(
                model=MODEL_NAME,
                contents=prompt,
            )
            logging.info(f"📊 Объем промпта: {count_resp.total_tokens} токенов")
        except Exception as count_err:
            logging.warning(f"Не удалось подсчитать токены: {count_err}")

        interaction = await client.aio.interactions.create(
            model=MODEL_NAME,
            input=prompt,
            response_format={"type": "text", "mime_type": "application/json"},
            safety_settings=SAFETY_SETTINGS,
        )
        clean_text = "{}"

        if interaction.usage:
            in_tokens = interaction.usage.total_input_tokens or 0
            out_tokens = interaction.usage.total_output_tokens or 0
            total_tokens = interaction.usage.total_tokens or (in_tokens + out_tokens)
            logging.info(
                f"📈 Использовано: Вход={in_tokens} | Выход={out_tokens} | Всего={total_tokens}"
            )

        text_response = interaction.output_text
        if not text_response:
            return {"reply": "⚠️ Модель вернула пустой ответ.", "updated_character_sheet": None}
        
        # 2. СНАЧАЛА СОХРАНЯЕМ В ИСТОРИЮ (даже если JSON будет битый, текст останется)
        # Мы сохраняем сырой текст ответа, чтобы история не прерывалась
        temp_reply = "Ошибка парсинга ответа" 
        
        # Попытка вытащить текст для истории даже из битого JSON
        try:
            # Временный парсинг только для истории
            clean_text = text_response.strip()
            if clean_text.startswith("```"):
                clean_text = "\n".join(clean_text.splitlines()[1:-1]).strip()
            
            # Если это JSON, берем поле reply
            temp_data = json.loads(clean_text)
            temp_reply = temp_data.get("reply", "Текст не найден")
        except:
            temp_reply = text_response[:200] + "... [Битый JSON]"

        # Добавляем в список и сохраняем в ФАЙЛ
        history.append({"user": user_input, "bot": temp_reply})
        if len(history) > 30: history = history[-30:]
        storage.save_json(config.get_hist_file(), history)

        # 3. А ТЕПЕРЬ СТРОГИЙ ПАРСИНГ ДЛЯ ОБНОВЛЕНИЯ ПЕРСОНАЖА
        parsed_response = json.loads(clean_text)
        
        logging.info(f"СЫРОЙ JSON ОТ ИИ:\n{json.dumps(parsed_response, ensure_ascii=False, indent=2)}")

        # Вызываем нашу функцию применения дельт
        updated_sheet, is_changed = storage.apply_character_deltas(char_sheet, parsed_response)

        # Сохраняем файл только если были реальные изменения параметров или хроники
        if is_changed:
            storage.save_json(config.get_char_file(), updated_sheet)

        if settlement_data:
            updated_settlement, is_set_changed = storage.apply_settlement_deltas(settlement_data, parsed_response)
            if is_set_changed:
                storage.save_json(config.get_settlement_file(), updated_settlement)

        return parsed_response

    except Exception as e:
        logging.error(f"Ошибка: {e}")
        return {"reply": f"Ошибка системы: {e}", "updated_character_sheet": None}