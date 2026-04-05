from fastapi import FastAPI, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import sqlite3, json, os, openpyxl, secrets, hashlib
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
from typing import List, Optional

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    init_db()

app.mount("/app", StaticFiles(directory="miniapp", html=True), name="miniapp")

CONTESTS = [
    {"id": "media",       "emoji": "📱", "name": "Медиакоммуникации «Удиви!»", "desc": "Создай медиапроект который удивит всех.",              "grades": "5-11 классы"},
    {"id": "drawing",     "emoji": "🎨", "name": "Компьютерный рисунок",        "desc": "Нарисуй работу в графическом редакторе.",              "grades": "1-11 классы"},
    {"id": "keyboard",    "emoji": "⌨️", "name": "Соло на клавиатуре",          "desc": "Соревнование по скорости и точности печати.",          "grades": "5-11 классы"},
    {"id": "voice",       "emoji": "🎙️", "name": "Озвучка мультфильма",         "desc": "Озвучь персонажей мультфильма своим голосом.",         "grades": "1-11 классы"},
    {"id": "projects",    "emoji": "💻", "name": "Защита проектов",              "desc": "Представь свой IT или научный проект жюри.",           "grades": "1-11 классы"},
    {"id": "scratch",     "emoji": "🐱", "name": "Программирование Scratch",     "desc": "Создай анимацию или игру в среде Scratch.",            "grades": "1-7 классы"},
    {"id": "sites",       "emoji": "🌐", "name": "Разработка сайта",             "desc": "Разработай полноценный сайт на любую тему.",           "grades": "7-11 классы"},
    {"id": "quest",       "emoji": "🗺️", "name": "Олимпиада-квест",              "desc": "Командное приключение с олимпиадными заданиями.",      "grades": "6-9 классы"},
    {"id": "robo",        "emoji": "🤖", "name": "Робототехника",                "desc": "Собери и запрограммируй робота.",                      "grades": "1-11 классы"},
    {"id": "interactive", "emoji": "🎮", "name": "Интерактив PRO",               "desc": "Создай интерактивный проект или презентацию.",         "grades": "4-7 классы"},
]
CONTEST_NAMES = [c["name"] for c in CONTESTS]

ACHIEVEMENTS = [
    {"key": "first_step",   "emoji": "👣", "name": "Первый шаг",           "desc": "Открыл Mini App",              "secret": False},
    {"key": "registered",   "emoji": "🎫", "name": "Официальный участник", "desc": "Зарегистрировался",            "secret": False},
    {"key": "early_bird",   "emoji": "🐦", "name": "Ранняя пташка",        "desc": "Один из первых 10 участников", "secret": False},
    {"key": "multi",        "emoji": "🎯", "name": "Многостаночник",        "desc": "Записался на 3+ конкурса",     "secret": False},
    {"key": "night_owl",    "emoji": "🦉", "name": "Ночная сова",           "desc": "???",                          "secret": True},
    {"key": "explorer",     "emoji": "🗺️", "name": "Исследователь",         "desc": "???",                          "secret": True},
    {"key": "social",       "emoji": "💬", "name": "Свой человек",          "desc": "???",                          "secret": True},
    {"key": "all_contests", "emoji": "⭐", "name": "Звезда фестиваля",      "desc": "Записался на все конкурсы",    "secret": True},
]

def get_db():
    conn = sqlite3.connect("itstars.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db(); c = conn.cursor()
    # Проверяем есть ли колонка school
    c.execute("PRAGMA table_info(participants)")
    cols = [row[1] for row in c.fetchall()]
    if cols and 'school' not in cols:
        # Пересоздаём таблицу с новой структурой
        c.execute("ALTER TABLE participants RENAME TO participants_old")
        c.execute("""CREATE TABLE participants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vk_id TEXT UNIQUE, full_name TEXT, school TEXT DEFAULT '',
            grade TEXT, city TEXT, contests TEXT, registered_at TEXT)""")
        c.execute("""INSERT INTO participants (vk_id,full_name,school,grade,city,contests,registered_at)
            SELECT vk_id,full_name,'',grade,city,contests,registered_at FROM participants_old""")
        c.execute("DROP TABLE participants_old")
    else:
        c.execute("""CREATE TABLE IF NOT EXISTS participants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vk_id TEXT UNIQUE, full_name TEXT, school TEXT DEFAULT '',
            grade TEXT, city TEXT, contests TEXT, registered_at TEXT,
            fingerprint TEXT DEFAULT '')""")
    # Добавить fingerprint если нет
    try:
        c.execute("ALTER TABLE participants ADD COLUMN fingerprint TEXT DEFAULT ''")
        conn.commit()
    except: pass
    c.execute("""CREATE TABLE IF NOT EXISTS achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vk_id TEXT, achievement_key TEXT, earned_at TEXT,
        UNIQUE(vk_id, achievement_key))""")
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE, password_hash TEXT,
        token TEXT UNIQUE, created_at TEXT)""")
    conn.commit(); conn.close()

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def generate_token() -> str:
    return secrets.token_hex(32)

def get_user_by_token(token: str):
    if not token: return None
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM users WHERE token=?", (token,))
    row = c.fetchone(); conn.close()
    return row

def get_user_by_email(email: str):
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email=?", (email.lower().strip(),))
    row = c.fetchone(); conn.close()
    return row

def give_achievement(vk_id, key):
    conn = get_db(); c = conn.cursor()
    try:
        c.execute("INSERT INTO achievements (vk_id,achievement_key,earned_at) VALUES (?,?,?)",
                  (vk_id, key, datetime.now().strftime("%d.%m.%Y %H:%M")))
        conn.commit(); return True
    except sqlite3.IntegrityError: return False
    finally: conn.close()

def get_achievements(vk_id):
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT achievement_key FROM achievements WHERE vk_id=?", (vk_id,))
    rows = c.fetchall(); conn.close()
    return [r[0] for r in rows]

class RegisterModel(BaseModel):
    vk_id: str; full_name: str; school: str; grade: str; city: str
    contests: List[str]; fingerprint: str = ""

class AchievementModel(BaseModel):
    vk_id: str; key: str

class AuthModel(BaseModel):
    email: str; password: str

# ─── Авторизация ──────────────────────────────────────────────────────────────

@app.post("/api/signup")
def api_signup(data: AuthModel):
    email = data.email.lower().strip()
    if not email or '@' not in email or len(email) < 5:
        raise HTTPException(status_code=422, detail="Введи корректный email")
    if not data.password or len(data.password) < 6:
        raise HTTPException(status_code=422, detail="Пароль минимум 6 символов")
    if get_user_by_email(email):
        raise HTTPException(status_code=400, detail="email_exists")
    token = generate_token()
    conn = get_db(); c = conn.cursor()
    c.execute("INSERT INTO users (email, password_hash, token, created_at) VALUES (?,?,?,?)",
              (email, hash_password(data.password), token, datetime.now().strftime("%d.%m.%Y %H:%M")))
    conn.commit(); conn.close()
    return {"success": True, "token": token, "email": email}

@app.post("/api/login")
def api_login(data: AuthModel):
    email = data.email.lower().strip()
    user = get_user_by_email(email)
    if not user or user["password_hash"] != hash_password(data.password):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    # Обновляем токен при каждом входе
    token = generate_token()
    conn = get_db(); c = conn.cursor()
    c.execute("UPDATE users SET token=? WHERE email=?", (token, email))
    conn.commit(); conn.close()
    return {"success": True, "token": token, "email": email}

@app.get("/api/me")
def api_me(authorization: Optional[str] = Header(None)):
    token = authorization.replace("Bearer ", "") if authorization else None
    user = get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Не авторизован")
    # Проверяем зарегистрирован ли на фестиваль
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM participants WHERE vk_id=?", (user["email"],))
    participant = c.fetchone(); conn.close()
    result = {"email": user["email"], "token": token, "registered": False}
    if participant:
        contests = json.loads(participant["contests"]) if participant["contests"] else []
        result.update({"registered": True, "full_name": participant["full_name"],
                       "school": participant["school"], "grade": participant["grade"],
                       "city": participant["city"], "contests": contests,
                       "registered_at": participant["registered_at"]})
    return result

@app.get("/api/contests")
def api_contests(): return {"contests": CONTESTS}

@app.get("/api/achievements_list")
def api_achievements(): return {"achievements": ACHIEVEMENTS}

@app.get("/api/participant/{vk_id}")
def api_participant(vk_id: str):
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM participants WHERE vk_id=?", (vk_id,))
    row = c.fetchone(); conn.close()
    if not row: return {"registered": False}
    earned = get_achievements(vk_id)
    contests = json.loads(row["contests"]) if row["contests"] else []
    return {"registered": True, "vk_id": row["vk_id"], "full_name": row["full_name"],
            "school": row["school"] if "school" in row.keys() else "",
            "grade": row["grade"], "city": row["city"], "contests": contests,
            "registered_at": row["registered_at"], "achievements": earned}

def moderate_with_ai(full_name: str, school: str, city: str) -> tuple:
    """Проверяет данные через Claude API. Возвращает (True, '') если ок или (False, 'ошибка')"""
    try:
        import urllib.request, json as j
        api_key = os.getenv("ANTHROPIC_API_KEY", "")
        if not api_key:
            return True, ""
        prompt = f"""Проверь данные регистрации участника фестиваля. Ответь ТОЛЬКО словом OK или BAD.

Имя и фамилия: {full_name}
Школа: {school}  
Город: {city}

Правила:
- OK если это похоже на настоящие имя/фамилию, название школы и город
- BAD если есть мат, оскорбления, бессмысленные слова, случайные буквы, названия еды/животных вместо школы или города
- BAD если город — не настоящий город (например "картошка", "дом", "нет")
- BAD если школа — не название учебного заведения (например "лох", "хз", "аааа")

Ответь только: OK или BAD"""

        payload = j.dumps({
            "model": "claude-haiku-4-5-20251001",
            "max_tokens": 5,
            "messages": [{"role": "user", "content": prompt}]
        }).encode()
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01",
                "x-api-key": api_key
            }
        )
        with urllib.request.urlopen(req, timeout=8) as r:
            result = j.loads(r.read())
            answer = result["content"][0]["text"].strip().upper()
            if "BAD" in answer:
                return False, "Пожалуйста, введи настоящие данные — имя, школу и город"
            return True, ""
    except Exception as e:
        return True, ""  # если API недоступен — пропускаем


    if not text or len(text.strip()) < 2:
        return False, "Введи имя и фамилию"
    words = [w for w in text.strip().split() if w]
    if len(words) < 2:
        return False, "Введи и имя и фамилию (2 слова)"
    for word in words:
        if len(word) < 2:
            return False, "Каждое слово минимум 2 буквы"
        if not any(c.isalpha() for c in word):
            return False, "Имя должно содержать буквы"
        # Только цифры или символы — не имя
        if all(not c.isalpha() for c in word):
            return False, "Введи настоящее имя"
    return True, ""

def is_valid_name(text: str) -> tuple:
    if not text or len(text.strip()) < 2:
        return False, "Введи имя и фамилию"
    words = [w for w in text.strip().split() if w]
    if len(words) < 2:
        return False, "Введи и имя и фамилию (2 слова)"
    for word in words:
        if len(word) < 2:
            return False, "Каждое слово минимум 2 буквы"
        if not any(c.isalpha() for c in word):
            return False, "Имя должно содержать буквы"
    return True, ""

def is_valid_city(text: str) -> tuple:
    if not text or len(text.strip()) < 2:
        return False, "Введи страну и город"
    if not any(c.isalpha() for c in text):
        return False, "Город должен содержать буквы"
    return True, ""


SCHOOL_NO_NUMBER = [
    'нис', 'bil', 'бил', 'назарбаев', 'nis', 'мектеп', 'мектебi',
    'зияткер', 'дарын', 'болашак', 'болашақ', 'умит', 'үміт',
]

def is_valid_school(text: str) -> tuple:
    if not text or len(text.strip()) < 5:
        return False, "Введи полное название школы (минимум 5 символов)"
    if not any(c.isalpha() for c in text):
        return False, "Название школы должно содержать буквы"
    text_lower = text.lower().strip()
    # Школа должна содержать номер ИЛИ быть из списка школ без номеров
    has_number = any(c.isdigit() for c in text)
    has_exception = any(kw in text_lower for kw in SCHOOL_NO_NUMBER)
    if not has_number and not has_exception:
        return False, "Укажи номер школы (например: Школа №1, Гимназия 5, Лицей №3)"
    return True, ""

def is_valid_grade(text: str) -> tuple:
    """Проверяет класс."""
    import re
    match = re.search(r'\b(\d+)\b', text)
    if not match:
        return False, "Введи номер класса (от 1 до 11)"
    grade = int(match.group(1))
    if grade < 1 or grade > 11:
        return False, "Класс должен быть от 1 до 11"
    return True, ""

@app.post("/api/register")
def api_register(data: RegisterModel):
    # Валидация всех полей
    checks = [
        is_valid_name(data.full_name),
        is_valid_city(data.city),
        is_valid_school(data.school),
        is_valid_grade(data.grade),
    ]
    for ok, msg in checks:
        if not ok:
            raise HTTPException(status_code=422, detail=msg)

    # Проверка fingerprint — защита от мультирегистрации
    if data.fingerprint:
        conn_fp = get_db(); c_fp = conn_fp.cursor()
        c_fp.execute("SELECT vk_id FROM participants WHERE fingerprint=?", (data.fingerprint,))
        existing = c_fp.fetchone(); conn_fp.close()
        if existing and existing[0] != data.vk_id:
            raise HTTPException(status_code=400, detail="already_registered")

    conn = get_db(); c = conn.cursor()
    try:
        c.execute("""INSERT INTO participants (vk_id,full_name,school,grade,city,contests,registered_at,fingerprint)
                     VALUES (?,?,?,?,?,?,?,?)""",
                  (data.vk_id, data.full_name, data.school, data.grade, data.city,
                   json.dumps(data.contests, ensure_ascii=False),
                   datetime.now().strftime("%d.%m.%Y %H:%M"), data.fingerprint))
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="already_registered")
    finally: conn.close()

    give_achievement(data.vk_id, "registered")
    conn2 = get_db(); c2 = conn2.cursor()
    c2.execute("SELECT COUNT(*) FROM participants"); total = c2.fetchone()[0]; conn2.close()
    if total <= 10: give_achievement(data.vk_id, "early_bird")
    if len(data.contests) >= 3: give_achievement(data.vk_id, "multi")
    if len(data.contests) == len(CONTESTS): give_achievement(data.vk_id, "all_contests")
    if datetime.now().hour < 5: give_achievement(data.vk_id, "night_owl")
    return {"success": True, "achievements": get_achievements(data.vk_id)}

@app.post("/api/achievement")
def api_achievement(data: AchievementModel):
    return {"success": give_achievement(data.vk_id, data.key)}

@app.get("/api/stats")
def api_stats():
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM participants"); total = c.fetchone()[0]
    c.execute("SELECT contests FROM participants"); rows = c.fetchall()
    contest_counts = {}
    for row in rows:
        try:
            for name in json.loads(row[0]):
                contest_counts[name] = contest_counts.get(name, 0) + 1
        except: pass
    c.execute("SELECT city, COUNT(*) as cnt FROM participants GROUP BY city ORDER BY cnt DESC LIMIT 5")
    by_city = [{"city": r[0], "count": r[1]} for r in c.fetchall()]
    c.execute("SELECT * FROM participants ORDER BY registered_at DESC")
    participants = []
    for r in c.fetchall():
        contests = json.loads(r["contests"]) if r["contests"] else []
        participants.append({"vk_id": r["vk_id"], "full_name": r["full_name"],
            "school": r["school"] if "school" in r.keys() else "",
            "grade": r["grade"], "city": r["city"], "contests": contests,
            "registered_at": r["registered_at"]})
    conn.close()
    # Сортируем по всем конкурсам из CONTESTS чтобы ничего не обрезалось
    by_contest = []
    for contest in CONTESTS:
        count = contest_counts.get(contest["name"], 0)
        by_contest.append({"name": contest["name"], "emoji": contest["emoji"],
                           "grades": contest["grades"], "count": count})
    return {"total": total, "by_contest": by_contest, "by_city": by_city, "participants": participants}

@app.get("/api/migrate")
def api_migrate():
    conn = get_db(); c = conn.cursor()
    try:
        c.execute("ALTER TABLE participants ADD COLUMN school TEXT DEFAULT ''")
        conn.commit()
        return {"success": True, "message": "Колонка school добавлена"}
    except Exception as e:
        return {"success": False, "message": str(e)}
    finally:
        conn.close()

@app.get("/api/reset")
def api_reset(key: str = ""):
    if key != "itstars2026admin":
        raise HTTPException(status_code=403, detail="Forbidden")
    conn = get_db(); c = conn.cursor()
    c.execute("DELETE FROM participants")
    c.execute("DELETE FROM achievements")
    conn.commit(); conn.close()
    return {"success": True, "message": "База данных очищена"}

@app.get("/api/export")
def api_export():
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM participants ORDER BY registered_at")
    rows = c.fetchall(); conn.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Участники IT STARS 2026"

    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill("solid", fgColor="0055CC")
    plus_fill = PatternFill("solid", fgColor="EDF5ED")
    minus_fill = PatternFill("solid", fgColor="FFF0F0")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Border(
        left=Side(style="thin", color="D0D8F0"), right=Side(style="thin", color="D0D8F0"),
        top=Side(style="thin", color="D0D8F0"), bottom=Side(style="thin", color="D0D8F0"))

    base_cols = ["№", "Имя и Фамилия", "Школа", "Класс", "Страна / Город", "Дата регистрации"]
    headers = base_cols + [f"{c['emoji']} {c['name']}\n({c['grades']})" for c in CONTESTS]

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center
        cell.border = thin
    ws.row_dimensions[1].height = 50

    for row_idx, row in enumerate(rows, 2):
        contests = json.loads(row["contests"]) if row["contests"] else []
        school = row["school"] if "school" in row.keys() else ""
        values = [row_idx-1, row["full_name"], school, row["grade"], row["city"], row["registered_at"]]
        for col, val in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col, value=val)
            cell.alignment = Alignment(horizontal="center" if col != 2 else "left", vertical="center")
            cell.border = thin

        for c_idx, contest in enumerate(CONTESTS):
            col = len(base_cols) + c_idx + 1
            participated = contest["name"] in contests
            cell = ws.cell(row=row_idx, column=col, value="+" if participated else "−")
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin
            cell.font = Font(bold=True, color="1A7A1A" if participated else "CC0000")
            cell.fill = plus_fill if participated else minus_fill

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 25
    ws.column_dimensions["C"].width = 25
    ws.column_dimensions["D"].width = 12
    ws.column_dimensions["E"].width = 22
    ws.column_dimensions["F"].width = 18
    for i in range(len(CONTESTS)):
        ws.column_dimensions[get_column_letter(7+i)].width = 18
    ws.freeze_panes = "A2"

    total_row = len(rows) + 2
    ws.cell(row=total_row, column=1, value="Итого:").font = Font(bold=True)
    ws.cell(row=total_row, column=2, value=f"{len(rows)} участников").font = Font(bold=True)
    for c_idx, contest in enumerate(CONTESTS):
        count = sum(1 for row in rows if contest["name"] in (json.loads(row["contests"]) if row["contests"] else []))
        col = len(base_cols) + c_idx + 1
        cell = ws.cell(row=total_row, column=col, value=count)
        cell.font = Font(bold=True, color="0055CC")
        cell.alignment = Alignment(horizontal="center", vertical="center")

    path = "participants_export.xlsx"
    wb.save(path)
    return FileResponse(path, filename=f"IT_STARS_2026_{datetime.now().strftime('%d.%m.%Y')}.xlsx",
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

if __name__ == "__main__":
    import uvicorn
    init_db()
    print("✅ Сервер запущен: http://localhost:8000")
    print("📱 Mini App: http://localhost:8000/app")
    print("📊 Excel: http://localhost:8000/api/export")
    uvicorn.run(app, host="0.0.0.0", port=8000)
