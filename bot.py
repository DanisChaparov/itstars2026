import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from vk_api.keyboard import VkKeyboard, VkKeyboardColor
import sqlite3, json
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()
TOKEN = os.getenv("VK_TOKEN")
GROUP_ID = int(os.getenv("VK_GROUP_ID", 237296832))

CONTESTS = [
    "📱 Медиакоммуникации «Удиви!» (5-11 кл.)",
    "🎨 Компьютерный рисунок (1-11 кл.)",
    "⌨️ Соло на клавиатуре (5-11 кл.)",
    "🎙️ Озвучка мультфильма (1-11 кл.)",
    "💻 Защита проектов (1-11 кл.)",
    "🐱 Программирование Scratch (1-7 кл.)",
    "🌐 Разработка сайта (7-11 кл.)",
    "🗺️ Олимпиада-квест (6-9 кл.)",
    "🤖 Робототехника (1-11 кл.)",
    "🎮 Интерактив PRO (4-7 кл.)",
]

def init_db():
    conn = sqlite3.connect("itstars.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS participants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vk_id TEXT UNIQUE, full_name TEXT, grade TEXT,
        city TEXT, contests TEXT, registered_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS states (
        vk_id TEXT PRIMARY KEY, state TEXT, data TEXT)""")
    conn.commit(); conn.close()

def set_state(vk_id, state, data=""):
    conn = sqlite3.connect("itstars.db"); c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO states VALUES (?,?,?)", (str(vk_id), state, data))
    conn.commit(); conn.close()

def get_state(vk_id):
    conn = sqlite3.connect("itstars.db"); c = conn.cursor()
    c.execute("SELECT state, data FROM states WHERE vk_id=?", (str(vk_id),))
    row = c.fetchone(); conn.close()
    return row if row else ("idle", "")

def clear_state(vk_id):
    conn = sqlite3.connect("itstars.db"); c = conn.cursor()
    c.execute("DELETE FROM states WHERE vk_id=?", (str(vk_id),)); conn.commit(); conn.close()

def save_participant(vk_id, full_name, grade, city, contests):
    conn = sqlite3.connect("itstars.db"); c = conn.cursor()
    try:
        c.execute("INSERT INTO participants (vk_id,full_name,grade,city,contests,registered_at) VALUES (?,?,?,?,?,?)",
                  (str(vk_id), full_name, grade, city, json.dumps(contests, ensure_ascii=False),
                   datetime.now().strftime("%d.%m.%Y %H:%M")))
        conn.commit(); return True
    except sqlite3.IntegrityError: return False
    finally: conn.close()

def is_registered(vk_id):
    conn = sqlite3.connect("itstars.db"); c = conn.cursor()
    c.execute("SELECT id FROM participants WHERE vk_id=?", (str(vk_id),))
    result = c.fetchone(); conn.close(); return result is not None

def get_participant(vk_id):
    conn = sqlite3.connect("itstars.db"); c = conn.cursor()
    c.execute("SELECT * FROM participants WHERE vk_id=?", (str(vk_id),))
    row = c.fetchone(); conn.close(); return row

def get_stats():
    conn = sqlite3.connect("itstars.db"); c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM participants"); total = c.fetchone()[0]
    c.execute("SELECT contests FROM participants"); rows = c.fetchall()
    contest_counts = {}
    for row in rows:
        try:
            for name in json.loads(row[0]):
                contest_counts[name] = contest_counts.get(name, 0) + 1
        except: pass
    c.execute("SELECT city, COUNT(*) FROM participants GROUP BY city ORDER BY COUNT(*) DESC LIMIT 5")
    by_city = c.fetchall(); conn.close()
    by_contest = sorted(contest_counts.items(), key=lambda x: x[1], reverse=True)
    return total, by_contest, by_city

def main_keyboard(registered=False):
    kb = VkKeyboard(one_time=False)
    if not registered: kb.add_button("📝 Зарегистрироваться", color=VkKeyboardColor.POSITIVE)
    else: kb.add_button("👤 Мой профиль", color=VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("🏆 Конкурсы", color=VkKeyboardColor.SECONDARY)
    kb.add_button("📊 Статистика", color=VkKeyboardColor.SECONDARY)
    kb.add_line()
    kb.add_button("❓ Помощь", color=VkKeyboardColor.SECONDARY)
    return kb.get_keyboard()

def contest_keyboard(selected):
    kb = VkKeyboard(one_time=False)
    for contest in CONTESTS:
        clean = contest
        mark = "✅ " if clean in selected else ""
        color = VkKeyboardColor.POSITIVE if clean in selected else VkKeyboardColor.SECONDARY
        kb.add_button(f"{mark}{contest}"[:40], color=color)
        kb.add_line()
    kb.add_button("✔️ Готово", color=VkKeyboardColor.PRIMARY)
    kb.add_line()
    kb.add_button("❌ Отмена", color=VkKeyboardColor.NEGATIVE)
    return kb.get_keyboard()

def send(vk, user_id, text, keyboard=None):
    params = {"user_id": user_id, "message": text, "random_id": 0, "peer_id": user_id}
    if keyboard: params["keyboard"] = keyboard
    vk.messages.send(**params)

def handle_message(vk, user_id, text):
    text = text.strip()
    state, data = get_state(user_id)
    registered = is_registered(user_id)

    if text.lower() in ["начать", "start", "привет", "/start", "меню"]:
        if registered:
            p = get_participant(user_id)
            contests = json.loads(p[5]) if p[5] else []
            send(vk, user_id, f"👋 С возвращением, {p[2]}!\n\nКонкурсы: {', '.join(contests)}", main_keyboard(True))
        else:
            send(vk, user_id, "⭐ Добро пожаловать на IT STARS 2026!\n\nМеждународный технологический фестиваль.\n\nВыбери действие 👇", main_keyboard(False))
        return

    if text == "📝 Зарегистрироваться":
        if registered:
            send(vk, user_id, "✅ Ты уже зарегистрирован!", main_keyboard(True)); return
        set_state(user_id, "reg_name")
        send(vk, user_id, "📝 Шаг 1/4 — Напиши Фамилию и Имя:\n\n⚠️ Сначала ФАМИЛИЯ, потом ИМЯ\nНапример: Иванов Иван"); return

    if state == "reg_name":
        if len(text) < 3: send(vk, user_id, "⚠️ Слишком короткое. Напиши полностью:"); return
        set_state(user_id, "reg_school", text)
        send(vk, user_id, f"✅ Имя: {text}\n\nШаг 2/5 — Напиши название школы:\n(например: Школа №1, г. Алматы)"); return

    if state == "reg_school":
        set_state(user_id, "reg_grade", f"{data}|{text}")
        send(vk, user_id, f"✅ Школа: {text}\n\nШаг 3/5 — Класс:\n(например: 10 класс)"); return

    if state == "reg_grade":
        set_state(user_id, "reg_city", f"{data}|{text}")
        send(vk, user_id, f"✅ Класс: {text}\n\nШаг 4/5 — Страна и город:\n(например: Казахстан, Алматы)"); return

    if state == "reg_city":
        parts = data.split("|")
        set_state(user_id, "reg_contest", f"{parts[0]}|{parts[1]}|{parts[2]}|{text}|")
        send(vk, user_id,
            f"✅ Город: {text}\n\nШаг 5/5 — Выбери конкурсы 👇\n"
            f"Можно несколько! Нажимай на конкурс чтобы отметить, потом «✔️ Готово»",
            contest_keyboard([])); return

    if state == "reg_contest":
        parts = data.split("|")
        full_name, school, grade, city = parts[0], parts[1], parts[2], parts[3]
        selected_raw = parts[4] if len(parts) > 4 else ""
        selected = [s for s in selected_raw.split(";;") if s]

        if text == "❌ Отмена":
            clear_state(user_id); send(vk, user_id, "❌ Отменено.", main_keyboard()); return

        if text == "✔️ Готово":
            if not selected:
                send(vk, user_id, "⚠️ Выбери хотя бы один конкурс!", contest_keyboard(selected)); return
            success = save_participant(user_id, full_name, grade, city, selected)
            clear_state(user_id)
            if success:
                contests_text = "\n".join([f"  {c}" for c in selected])
                send(vk, user_id,
                    f"🎉 Регистрация подтверждена!\n\n"
                    f"⭐ IT STARS 2026\n\n"
                    f"👤 {full_name}\n🏫 {school}\n📚 {grade}\n🌍 {city}\n"
                    f"🏆 Конкурсы:\n{contests_text}\n\nДо встречи на фестивале! 🚀",
                    main_keyboard(True))
            else:
                send(vk, user_id, "⚠️ Ошибка. Попробуй снова.", main_keyboard())
            return

        # Переключаем выбор
        clean_text = text.replace("✅ ", "")
        if clean_text in CONTESTS:
            if clean_text in selected: selected.remove(clean_text)
            else: selected.append(clean_text)
            new_data = f"{full_name}|{school}|{grade}|{city}|{';;'.join(selected)}"
            set_state(user_id, "reg_contest", new_data)
            selected_text = ", ".join([c.split(" (")[0] for c in selected]) if selected else "пока ничего"
            send(vk, user_id, f"Выбрано: {selected_text}\n\nПродолжай или нажми «✔️ Готово»", contest_keyboard(selected))
        else:
            send(vk, user_id, "Выбери конкурс из списка 👇", contest_keyboard(selected))
        return

    if text == "👤 Мой профиль":
        p = get_participant(user_id)
        if p:
            contests = json.loads(p[5]) if p[5] else []
            contests_text = "\n".join([f"  {c}" for c in contests])
            send(vk, user_id,
                f"👤 Профиль\n\nИмя: {p[2]}\nКласс: {p[3]}\nГород: {p[4]}\n"
                f"Конкурсы:\n{contests_text}\nДата: {p[6]}", main_keyboard(True))
        else:
            send(vk, user_id, "Не зарегистрирован.", main_keyboard())
        return

    if text == "🏆 Конкурсы":
        contests_text = "\n".join(CONTESTS)
        send(vk, user_id, f"🏆 Конкурсы IT STARS 2026:\n\n{contests_text}", main_keyboard(registered)); return

    if text == "📊 Статистика":
        total, by_contest, by_city = get_stats()
        out = f"📊 Статистика IT STARS 2026\n\n👥 Всего: {total}\n\n"
        if by_contest:
            out += "🏆 По конкурсам:\n"
            for contest, count in by_contest[:5]: out += f"  {contest.split('(')[0].strip()} — {count}\n"
        if by_city:
            out += "\n🌍 Топ городов:\n"
            for city, count in by_city: out += f"  {city} — {count}\n"
        send(vk, user_id, out, main_keyboard(registered)); return

    if text == "❓ Помощь":
        send(vk, user_id,
            "❓ Помощь\n\n📝 Зарегистрироваться — подать заявку\n"
            "👤 Мой профиль — твои данные\n🏆 Конкурсы — список конкурсов\n"
            "📊 Статистика — кол-во участников\n\n"
            "По вопросам пиши в сообщения сообщества.", main_keyboard(registered)); return

    send(vk, user_id, "Не понял 🤔 Используй кнопки 👇", main_keyboard(registered))

def main():
    init_db()
    vk_session = vk_api.VkApi(token=TOKEN)
    vk = vk_session.get_api()
    longpoll = VkBotLongPoll(vk_session, GROUP_ID)
    print("✅ IT STARS бот запущен!")
    for event in longpoll.listen():
        if event.type == VkBotEventType.MESSAGE_NEW and event.obj.message['from_id'] > 0:
            handle_message(vk, event.obj.message['from_id'], event.obj.message['text'])

if __name__ == "__main__":
    main()
