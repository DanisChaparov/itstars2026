from fastapi import FastAPI, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import sqlite3, json, os, openpyxl, secrets, hashlib, re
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
    {"id": "media",       "emoji": "📱", "name": "Медиакоммуникации «Удиви!»", "desc": "Создай медиапроект который удивит всех.",         "grades": "5-11 классы"},
    {"id": "drawing",     "emoji": "🎨", "name": "Компьютерный рисунок",        "desc": "Нарисуй работу в графическом редакторе.",         "grades": "1-11 классы"},
    {"id": "keyboard",    "emoji": "⌨️", "name": "Соло на клавиатуре",          "desc": "Соревнование по скорости и точности печати.",     "grades": "5-11 классы"},
    {"id": "voice",       "emoji": "🎙️", "name": "Озвучка мультфильма",         "desc": "Озвучь персонажей мультфильма своим голосом.",    "grades": "1-11 классы"},
    {"id": "projects",    "emoji": "💻", "name": "Защита проектов",              "desc": "Представь свой IT или научный проект жюри.",      "grades": "1-11 классы"},
    {"id": "scratch",     "emoji": "🐱", "name": "Программирование Scratch",     "desc": "Создай анимацию или игру в среде Scratch.",       "grades": "1-7 классы"},
    {"id": "sites",       "emoji": "🌐", "name": "Разработка сайта",             "desc": "Разработай полноценный сайт на любую тему.",      "grades": "7-11 классы"},
    {"id": "quest",       "emoji": "🗺️", "name": "Олимпиада-квест",              "desc": "Командное приключение с олимпиадными заданиями.", "grades": "6-9 классы"},
    {"id": "robo",        "emoji": "🤖", "name": "Робототехника",                "desc": "Собери и запрограммируй робота.",                 "grades": "1-11 классы"},
    {"id": "interactive", "emoji": "🎮", "name": "Интерактив PRO",               "desc": "Создай интерактивный проект или презентацию.",    "grades": "4-7 классы"},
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
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE, password_hash TEXT,
        token TEXT UNIQUE, created_at TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS participants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vk_id TEXT UNIQUE, full_name TEXT, school TEXT DEFAULT '',
        grade TEXT, city TEXT, contests TEXT, registered_at TEXT,
        fingerprint TEXT DEFAULT '')""")
    c.execute("""CREATE TABLE IF NOT EXISTS achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vk_id TEXT, achievement_key TEXT, earned_at TEXT,
        UNIQUE(vk_id, achievement_key))""")
    # Миграции
    for col in [("school","TEXT DEFAULT ''"), ("fingerprint","TEXT DEFAULT ''")]:
        try:
            c.execute(f"ALTER TABLE participants ADD COLUMN {col[0]} {col[1]}")
        except: pass
    try:
        c.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
    except: pass
    conn.commit(); conn.close()

def hash_password(p): return hashlib.sha256(p.encode()).hexdigest()
def generate_token(): return secrets.token_hex(32)

def get_user_by_token(token):
    if not token: return None
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM users WHERE token=?", (token,))
    row = c.fetchone(); conn.close(); return row

def get_user_by_email(email):
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM users WHERE email=?", (email,))
    row = c.fetchone(); conn.close(); return row

def give_achievement(vk_id, key):
    conn = get_db(); c = conn.cursor()
    try:
        c.execute("INSERT INTO achievements (vk_id,achievement_key,earned_at) VALUES (?,?,?)",
                  (vk_id, key, datetime.now().strftime("%d.%m.%Y %H:%M")))
        conn.commit(); return True
    except: return False
    finally: conn.close()

def get_achievements(vk_id):
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT achievement_key FROM achievements WHERE vk_id=?", (vk_id,))
    rows = c.fetchall(); conn.close()
    return [r[0] for r in rows]

# ─── Валидация ────────────────────────────────────────────────────────────────
VALID_CITIES = {
    "алматы","нур-султан","астана","нурсултан","шымкент","актобе","тараз",
    "павлодар","усть-каменогорск","семей","атырау","костанай","кызылорда",
    "уральск","петропавловск","актау","темиртау","туркестан","кокшетау",
    "талдыкорган","экибастуз","рудный","жезказган","балхаш","сатпаев",
    "кентау","жанаозен","степногорск","щучинск","аксай","караганда","карагандa",
    "москва","санкт-петербург","новосибирск","екатеринбург","казань",
    "нижний новгород","челябинск","самара","омск","ростов-на-дону","уфа",
    "красноярск","пермь","воронеж","волгоград","краснодар","саратов","тюмень",
    "тольятти","ижевск","барнаул","иркутск","ульяновск","хабаровск","ярославль",
    "владивосток","махачкала","томск","оренбург","кемерово","новокузнецк",
    "рязань","астрахань","набережные челны","пенза","липецк","тула","киров",
    "чебоксары","калининград","брянск","курск","иваново","магнитогорск","тверь",
    "ставрополь","белгород","сочи","симферополь","нижний тагил","нижневартовск",
    "минск","гомель","могилёв","витебск","гродно","брест","бобруйск","барановичи",
    "баку","гянджа","сумгайыт","мингечевир","нахчыван","ленкорань",
    "бишкек","ош","джалал-абад","каракол","токмок",
    "ташкент","самарканд","наманган","андижан","фергана","бухара",
    "душанбе","худжанд","куляб",
    "ашхабад","туркменабат","мары","дашогуз",
    "ереван","гюмри","ванадзор",
    "тбилиси","кутаиси","батуми","рустави",
    "киев","харьков","одесса","днепр","запорожье","львов","николаев","херсон",
}

def is_valid_city(text: str) -> tuple:
    if not text or len(text.strip()) < 2:
        return False, "Введи страну и город"
    if not any(c.isalpha() for c in text):
        return False, "Город должен содержать буквы"
    # Берём часть после запятой как город
    parts = text.split(',')
    city_part = parts[-1].strip().lower() if len(parts) > 1 else text.strip().lower()
    # Очищаем от лишних символов
    city_clean = city_part.replace('-', ' ').replace('ё', 'е').strip()
    city_words = [w.strip() for w in city_clean.split() if len(w.strip()) >= 2]
    # Только точное совпадение
    for word in city_words:
        word_norm = word.replace('ё', 'е')
        if word_norm in VALID_CITIES or word in VALID_CITIES:
            return True, ""
    return False, "Город не найден. Напиши: Казахстан, Алматы"

def validate_registration(full_name, school, grade, city, contests):
    # Имя — минимум 2 слова, каждое с заглавной буквы
    words = [w for w in full_name.strip().split() if len(w) >= 2]
    if len(words) < 2:
        return "Введи имя и фамилию (2 слова)"
    for w in words:
        if not any(c.isalpha() for c in w):
            return "Имя должно содержать буквы"
        if not w[0].isupper():
            return "Имя и фамилия должны начинаться с заглавной буквы"
    # Класс — число 1-11
    m = re.search(r'\b(\d+)\b', grade)
    if not m or not (1 <= int(m.group(1)) <= 11):
        return "Класс: введи число от 1 до 11"
    # Школа — минимум 3 символа, должен быть номер или ключевое слово без номера
    if len(school.strip()) < 3 or not any(c.isalpha() for c in school):
        return "Введи название школы (минимум 3 символа)"
    school_lower = school.lower()
    has_number = any(c.isdigit() for c in school)
    no_number_ok = any(kw in school_lower for kw in ['нис','bil','бил','назарбаев','nis','зияткер','дарын','болашак'])
    if not has_number and not no_number_ok:
        return "Укажи номер школы (например: Школа №1, Гимназия 5)"
    # Город — должна быть запятая (страна, город)
    if ',' not in city:
        return "Напиши страну и город через запятую: Казахстан, Алматы"
    # Проверяем город по списку
    ok, msg = is_valid_city(city)
    if not ok:
        return msg
    # Конкурсы
    if not contests:
        return "Выбери хотя бы один конкурс"
    return None

# ─── Модели ───────────────────────────────────────────────────────────────────
class AuthModel(BaseModel):
    email: str; password: str

class RegisterModel(BaseModel):
    vk_id: str; full_name: str; school: str; grade: str
    city: str; contests: List[str]; fingerprint: str = ""

class AchievementModel(BaseModel):
    vk_id: str; key: str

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
    c.execute("INSERT INTO users (email,password_hash,token,created_at) VALUES (?,?,?,?)",
              (email, hash_password(data.password), token, datetime.now().strftime("%d.%m.%Y %H:%M")))
    conn.commit(); conn.close()
    return {"success": True, "token": token, "email": email}

@app.post("/api/login")
def api_login(data: AuthModel):
    email = data.email.lower().strip()
    user = get_user_by_email(email)
    if not user or user["password_hash"] != hash_password(data.password):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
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
    conn = get_db(); c = conn.cursor()
    c.execute("SELECT * FROM participants WHERE vk_id=?", (user["email"],))
    p = c.fetchone(); conn.close()
    result = {"email": user["email"], "token": token, "registered": False}
    if p:
        contests = json.loads(p["contests"]) if p["contests"] else []
        result.update({"registered": True, "full_name": p["full_name"],
                       "school": p["school"] or "", "grade": p["grade"],
                       "city": p["city"], "contests": contests,
                       "registered_at": p["registered_at"],
                       "achievements": get_achievements(user["email"])})
    return result

# ─── API ──────────────────────────────────────────────────────────────────────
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
    contests = json.loads(row["contests"]) if row["contests"] else []
    return {"registered": True, "vk_id": row["vk_id"], "full_name": row["full_name"],
            "school": row["school"] or "", "grade": row["grade"],
            "city": row["city"], "contests": contests,
            "registered_at": row["registered_at"],
            "achievements": get_achievements(row["vk_id"])}

@app.post("/api/register")
def api_register(data: RegisterModel):
    error = validate_registration(data.full_name, data.school, data.grade, data.city, data.contests)
    if error:
        raise HTTPException(status_code=422, detail=error)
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
            "school": r["school"] or "", "grade": r["grade"],
            "city": r["city"], "contests": contests, "registered_at": r["registered_at"]})
    conn.close()
    by_contest = [{"name": c["name"], "emoji": c["emoji"], "grades": c["grades"],
                   "count": contest_counts.get(c["name"], 0)} for c in CONTESTS]
    return {"total": total, "by_contest": by_contest, "by_city": by_city, "participants": participants}

@app.get("/api/migrate")
def api_migrate():
    conn = get_db(); c = conn.cursor()
    try:
        c.execute("ALTER TABLE participants ADD COLUMN school TEXT DEFAULT ''")
        conn.commit()
        return {"success": True, "message": "OK"}
    except Exception as e:
        return {"success": False, "message": str(e)}
    finally: conn.close()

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

    wb = openpyxl.Workbook(); ws = wb.active
    ws.title = "Участники IT STARS 2026"
    hf = Font(bold=True, color="FFFFFF", size=11)
    hfill = PatternFill("solid", fgColor="0055CC")
    plus_fill = PatternFill("solid", fgColor="EDF5ED")
    minus_fill = PatternFill("solid", fgColor="FFF0F0")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Border(left=Side(style="thin", color="D0D8F0"), right=Side(style="thin", color="D0D8F0"),
                  top=Side(style="thin", color="D0D8F0"), bottom=Side(style="thin", color="D0D8F0"))

    base_cols = ["№", "Имя и Фамилия", "Школа", "Класс", "Страна / Город", "Дата регистрации"]
    headers = base_cols + [f"{c['emoji']} {c['name']}\n({c['grades']})" for c in CONTESTS]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = hf; cell.fill = hfill; cell.alignment = center; cell.border = thin
    ws.row_dimensions[1].height = 50

    for ri, row in enumerate(rows, 2):
        contests = json.loads(row["contests"]) if row["contests"] else []
        school = row["school"] or ""
        values = [ri-1, row["full_name"], school, row["grade"], row["city"], row["registered_at"]]
        for col, val in enumerate(values, 1):
            cell = ws.cell(row=ri, column=col, value=val)
            cell.alignment = Alignment(horizontal="left" if col==2 else "center", vertical="center")
            cell.border = thin
        for ci, contest in enumerate(CONTESTS):
            col = len(base_cols) + ci + 1
            participated = contest["name"] in contests
            cell = ws.cell(row=ri, column=col, value="+" if participated else "−")
            cell.alignment = center; cell.border = thin
            cell.font = Font(bold=True, color="1A7A1A" if participated else "CC0000")
            cell.fill = plus_fill if participated else minus_fill

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 25
    ws.column_dimensions["C"].width = 25
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 22
    ws.column_dimensions["F"].width = 18
    for i in range(len(CONTESTS)):
        ws.column_dimensions[get_column_letter(7+i)].width = 18
    ws.freeze_panes = "A2"

    path = "participants_export.xlsx"
    wb.save(path)
    return FileResponse(path, filename=f"IT_STARS_2026_{datetime.now().strftime('%d.%m.%Y')}.xlsx",
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

if __name__ == "__main__":
    import uvicorn
    init_db()
    print("✅ Сервер запущен: http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
