import json
import logging
import os
import shutil
import config

def load_system_role():
    """Читает файл роли ГМ-а для текущего мира"""
    path = config.get_sys_role_file()
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    return "Ты — Гейм-мастер ролевой игры."

def load_combined_lore():
    lore_path = config.get_lore_folder()
    combined_text = ""
    if not os.path.exists(lore_path):
        return "Лор отсутствует."

    for filename in sorted(os.listdir(lore_path)):
        if filename.endswith((".md", ".txt", ".csv")):
            file_path = os.path.join(lore_path, filename)
            content = None
            for encoding in ("utf-8", "windows-1251"):
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue
                except Exception as e:
                    logging.error(f"Не удалось прочитать файл {filename}: {e}")
                    break
            if content is not None:
                combined_text += f"\n\n--- [{filename}] ---\n{content}"
    return combined_text

def load_json(filepath):
    try:
        if not os.path.exists(filepath):
            return [] if "history" in str(filepath) else {}
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return [] if "history" in str(filepath) else {}

def save_json(filepath, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def create_backup():
    try:
        shutil.copy2(config.get_char_file(), config.get_backup_char())
        shutil.copy2(config.get_hist_file(), config.get_backup_hist())
        # ДОБАВЛЕНО:
        if os.path.exists(config.get_settlement_file()):
            shutil.copy2(config.get_settlement_file(), config.get_backup_settlement())
    except: pass

def restore_backup():
    try:
        shutil.copy2(config.get_backup_char(), config.get_char_file())
        shutil.copy2(config.get_backup_hist(), config.get_hist_file())
        # ДОБАВЛЕНО:
        if os.path.exists(config.get_backup_settlement()):
            shutil.copy2(config.get_backup_settlement(), config.get_settlement_file())
        return True
    except: return False

def reset_game_files():
    if os.path.exists(config.get_temp_file()):
        shutil.copy2(config.get_temp_file(), config.get_char_file())
        save_json(config.get_hist_file(), [])
        # ДОБАВЛЕНО:
        if os.path.exists(config.get_temp_settlement_file()):
            shutil.copy2(config.get_temp_settlement_file(), config.get_settlement_file())
        return True
    return False

def apply_character_deltas(char_sheet, deltas):
    """Универсальный обработчик точечных изменений листа персонажа."""
    is_changed = False

    # 1. Хроника
    new_chronicle = deltas.get("chronicle_new_entry")
    if new_chronicle:
        char_sheet.setdefault("chronicle", []).append(new_chronicle)
        is_changed = True

   # 2. Обновление Статистики (EP, Max Магикулы, Current Магикулы)
    stats_updates = deltas.get("stats_updates", {})
    if stats_updates:
        if stats_updates.get("ep") is not None:
            char_sheet["stats"]["ep"] = stats_updates["ep"]
            is_changed = True
            
        if stats_updates.get("magucules_max") is not None:
            char_sheet["stats"]["magucules"]["max"] = stats_updates["magucules_max"]
            is_changed = True
            
        change = stats_updates.get("magucules_current_change")
        if change is not None and change != 0:
            cur = char_sheet.get("stats", {}).get("magucules", {}).get("current", 0)
            mx = char_sheet.get("stats", {}).get("magucules", {}).get("max", cur)
            char_sheet["stats"]["magucules"]["current"] = max(0, min(cur + change, mx))
            is_changed = True

    # 3. Личные данные (Ранг, Класс, Раса, Имя)
    p_data = deltas.get("personal_data_updates")
    if p_data:  # Защита от None
        for key, value in p_data.items():
            if key in char_sheet.get("personal_data", {}):
                char_sheet["personal_data"][key] = value
                is_changed = True

    # 4. Инвентарь (Желудок и Физический)
    inv_changes = deltas.get("inventory_changes")
    if inv_changes:  # Защита от None
        for inv_type in ["stomach", "physical"]:
            changes = inv_changes.get(inv_type)
            if changes:  # Защита от None внутри массивов
                inv_key = f"inventory_{inv_type}"
                inventory = char_sheet.setdefault(inv_key, [])
                for change in changes:
                    action = change.get("action")
                    item_name = change.get("name")
                    qty = change.get("quantity", 1)
                    
                    if action == "add":
                        found = next((i for i in inventory if i["name"] == item_name), None)
                        if found and isinstance(found.get("quantity"), int) and isinstance(qty, int):
                            found["quantity"] += qty
                        elif not found:
                            inventory.append({
                                "name": item_name, 
                                "quantity": qty, 
                                "description": change.get("description", "")
                            })
                        is_changed = True
                    elif action == "remove":
                        found = next((i for i in inventory if i["name"] == item_name), None)
                        if found and isinstance(found.get("quantity"), int) and isinstance(qty, int):
                            found["quantity"] = max(0, found["quantity"] - qty)
                            if found["quantity"] == 0:
                                inventory.remove(found)
                        is_changed = True
    
    # 5. Добавление Навыков (в любые категории)
    skills_added = deltas.get("skills_added", [])
    for skill in skills_added:
        cat = skill.get("category")
        data = skill.get("data")
        
        # Корневые навыки
        if cat in ["Ultimate", "unique", "race_inherent", "resistances", "extra"]:
            char_sheet["skills"].setdefault(cat, []).append(data)
            is_changed = True
        # Вложенные общие навыки (common.Casual, common.Combat)
        elif cat and cat.startswith("common."):
            sub_cat = cat.split(".")[1]
            char_sheet["skills"].setdefault("common", {}).setdefault(sub_cat, []).append(data)
            is_changed = True
        # Под-навыки для уникальных (например: unique.Великий Мудрец)
        elif cat and cat.startswith("unique."):
            unique_name = cat.split(".")[1]
            for u_skill in char_sheet["skills"].get("unique", []):
                if u_skill.get("name") == unique_name:
                    u_skill.setdefault("sub_skills", []).append(data)
                    is_changed = True

    # 6. Добавление прочих сущностей (Спутники, Процессы, Защиты, Формы)
    entities_added = deltas.get("entities_added", [])
    for ent in entities_added:
        cat = ent.get("category")
        data = ent.get("data")
        if cat in ["followers", "internal_processes", "divine_protections", "mimicry_forms"]:
            char_sheet.setdefault(cat, []).append(data)
            is_changed = True

    # 7. Удаление сущностей (например, внутренний процесс завершился)
    entities_removed = deltas.get("entities_removed", [])
    for ent in entities_removed:
        cat = ent.get("category")
        name = ent.get("name")
        if cat in char_sheet:
            char_sheet[cat] = [item for item in char_sheet[cat] if item.get("name") != name]
            is_changed = True

    return char_sheet, is_changed


def apply_settlement_deltas(settlement, deltas):
    """Применяет изменения к поселению."""
    is_changed = False
    updates = deltas.get("settlement_updates")
    if not updates: 
        return settlement, is_changed

   # 1. Базовые обновления
    basic = updates.get("basic_updates")
    if basic:
        for k, v in basic.items():
            if v is not None:
                settlement.setdefault("basic_info", {})[k] = v
                is_changed = True

    # 1.5 Демография (расы и авто-подсчет населения)
    demo_changes = updates.get("demographics_changes")
    if demo_changes:
        demo_dict = settlement.setdefault("demographics", {})
        races_list = demo_dict.setdefault("races", [])
        for change in demo_changes:
            action = change.get("action")
            race_name = change.get("race")
            qty = change.get("quantity", 0)
            
            if action == "add":
                found = next((r for r in races_list if r["name"] == race_name), None)
                if found:
                    found["count"] += qty
                else:
                    races_list.append({"name": race_name, "count": qty})
                is_changed = True
            elif action == "remove":
                found = next((r for r in races_list if r["name"] == race_name), None)
                if found:
                    found["count"] = max(0, found["count"] - qty)
                is_changed = True
        
        # Автоматически пересчитываем общее население
        demo_dict["population_total"] = sum(r.get("count", 0) for r in races_list)

    # 2. Казна (траты или доходы)
    treasury = updates.get("treasury_changes")
    if treasury:
        for coin, change in treasury.items():
            if coin in settlement.get("economy", {}).get("treasury", {}):
                current = settlement["economy"]["treasury"][coin]
                settlement["economy"]["treasury"][coin] = max(0, current + change)
                is_changed = True

    # 3. Ресурсы
    res_changes = updates.get("resources_changes")
    if res_changes:
        resources = settlement.setdefault("economy", {}).setdefault("resources", [])
        for change in res_changes:
            action = change.get("action")
            name = change.get("name")
            qty = change.get("quantity", 0)
            
            if action == "add":
                found = next((r for r in resources if r["name"] == name), None)
                if found:
                    found["quantity"] += qty
                else:
                    resources.append({"name": name, "quantity": qty, "unit": change.get("unit", "ед.")})
                is_changed = True
            elif action == "remove":
                found = next((r for r in resources if r["name"] == name), None)
                if found:
                    found["quantity"] = max(0, found["quantity"] - qty)
                is_changed = True

    # 4. Постройки
    buildings_added = updates.get("buildings_added")
    if buildings_added:
        b_list = settlement.setdefault("infrastructure", {}).setdefault("buildings", [])
        for b in buildings_added:
            b_list.append(b)
            settlement["infrastructure"]["buildings_total"] += b.get("quantity", 1)
        is_changed = True

    # 5. Персонал / Отряды
    personnel_added = updates.get("personnel_added")
    if personnel_added:
        for p in personnel_added:
            cat = p.get("category") # 'masters_and_specialists' или 'military_squads'
            data = p.get("data")
            if cat in settlement.get("personnel", {}):
                settlement["personnel"][cat].append(data)
                is_changed = True

    return settlement, is_changed