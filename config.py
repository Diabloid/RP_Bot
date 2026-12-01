import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Глобальное состояние
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WORLDS_BASE_DIR = os.path.join(BASE_DIR, "data", "worlds")
STATE_FILE = os.path.join(BASE_DIR, "data", "current_world.txt")

def get_current_world():
    """Читает текущий мир из файла. Если файла нет - возвращает 'slime'"""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return f.read().strip()
    return "slime"

def set_current_world(world_name):
    """Сохраняет выбор мира в файл"""
    with open(STATE_FILE, 'w', encoding='utf-8') as f:
        f.write(world_name)

# Все функции-геттеры теперь используют get_current_world()
def get_world_path():
    return os.path.join(WORLDS_BASE_DIR, get_current_world())

def get_char_file(): return os.path.join(get_world_path(), "character.json")
def get_hist_file(): return os.path.join(get_world_path(), "history.json")
def get_temp_file(): return os.path.join(get_world_path(), "character_template.json")
def get_sys_role_file(): return os.path.join(get_world_path(), "system_role.md")
def get_reset_file(): return os.path.join(get_world_path(), "reset.md")
def get_lore_folder(): return os.path.join(get_world_path(), "lore")
def get_settlement_file(): return os.path.join(get_world_path(), "settlement.json")
def get_temp_settlement_file(): return os.path.join(get_world_path(), "settlement_template.json")

# Бэкапы
def get_backup_char(): return os.path.join(get_world_path(), "character_backup.json")
def get_backup_hist(): return os.path.join(get_world_path(), "history_backup.json")
def get_backup_settlement(): return os.path.join(get_world_path(), "settlement_backup.json")