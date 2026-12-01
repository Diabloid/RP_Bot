# RP_Bot

A modular Telegram AI Game Master bot for text-based role-playing games, built with **aiogram** and **Google GenAI** (`google-genai`, `gemini-4-hydrogen`).

## Features

- **Multi-world support** (`data/worlds/`): `slime`, `fallout`, `arkanum`, `witcher`, `Cultivation`
- **Lore & role context:** automatically loads world system prompts (`system_role.md`) and lore files (`.md`, `.txt`, `.csv`)
- **State persistence & backups:** tracks character sheets, settlements, and turn history in JSON with automatic pre-turn backups
- **JSON-driven delta updates:** updates stats, inventory, skills, entities, and settlements from structured AI responses

## Bot Commands

- `/start` — check bot status and active world
- `/world <name>` — switch to another world
- `/hero` — view character status
- `/village` — view settlement status
- `/undo` — roll back the last turn from backup
- `/reset` — reset the active world to its template state

## Quick Start

1. Install dependencies:
   ```bash
   pip install aiogram python-dotenv google-genai
   ```

2. Create a `.env` file in the project root:
   ```env
   BOT_TOKEN=your_telegram_bot_token
   GEMINI_API_KEY=your_gemini_api_key
   ```

3. Run the bot:
   ```bash
   python main.py
   ```
