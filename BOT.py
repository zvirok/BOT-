from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup
from aiogram.utils import executor

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from datetime import datetime
import json
import os

API_TOKEN = "8646784987:AAH2KpZZd2CydZ0IPO5WpQdeGUBtwOE8C34"

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)

# --- БАЗА ---
DB_FILE = "db.json"

def load_db():
    if not os.path.exists(DB_FILE):
        return {"clients": {}, "acts": [], "counter": 1}
    with open(DB_FILE, "r") as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

db = load_db()

user_data = {}
user_state = {}

# --- МЕНЮ ---
main_menu = ReplyKeyboardMarkup(resize_keyboard=True)
main_menu.add("📦 Повітропроводи", "🔩 Фітинги")
main_menu.add("🧾 Згенерувати акт")

duct_menu = ReplyKeyboardMarkup(resize_keyboard=True)
duct_menu.add("Ø100", "Ø125", "Ø160", "Ø200")
duct_menu.add("200x100", "300x150", "400x200")
duct_menu.add("⬅️ Назад")

fitting_menu = ReplyKeyboardMarkup(resize_keyboard=True)
fitting_menu.add("Коліно 90°", "Коліно 45°")
fitting_menu.add("Трійник", "Перехід", "Заглушка")
fitting_menu.add("⬅️ Назад")

# --- START ---
@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    user_data[message.from_user.id] = {"items": []}
    user_state[message.from_user.id] = "workers"
    await message.answer("👷 Введи працівників (Іван,Петро 10):")

# --- ОСНОВНА ЛОГІКА ---
@dp.message_handler()
async def handle(message: types.Message):
    user_id = message.from_user.id
    state = user_state.get(user_id)

    # --- ПРАЦІВНИКИ ---
    if state == "workers":
        try:
            parts = message.text.split()
            names = parts[0].split(",")
            hours = float(parts[1])

            user_data[user_id]["workers"] = {
                "names": names,
                "hours": hours
            }

            user_state[user_id] = "object"
            await message.answer("📍 Назва об'єкта:")
        except:
            await message.answer("❌ Формат: Іван,Петро 10")
        return

    # --- ОБ'ЄКТ ---
    if state == "object":
        user_data[user_id]["object"] = message.text
        user_state[user_id] = "client"
        await message.answer("👤 Замовник:")
        return

    # --- КЛІЄНТ ---
    if state == "client":
        user_data[user_id]["client"] = message.text
        db["clients"][message.text] = {"address": ""}
        save_db(db)

        user_state[user_id] = "address"
        await message.answer("🏢 Адреса:")
        return

    # --- АДРЕСА ---
    if state == "address":
        user_data[user_id]["address"] = message.text
        db["clients"][user_data[user_id]["client"]]["address"] = message.text
        save_db(db)

        user_state[user_id] = None
        await message.answer("👇 Додавай роботи:", reply_markup=main_menu)
        return

    # --- КІЛЬКІСТЬ ---
    if isinstance(state, tuple):
        type_item, name = state

        try:
            qty = float(message.text)
        except:
            await message.answer("Введи число")
            return

        if type_item == "duct":
            user_data[user_id]["items"].append((name, f"{qty} м"))
        else:
            user_data[user_id]["items"].append((name, f"{int(qty)} шт"))

        user_state[user_id] = None
        await message.answer(f"✅ Додано: {name}", reply_markup=main_menu)
        return

# --- КНОПКИ ---
@dp.message_handler(lambda m: m.text == "📦 Повітропроводи")
async def ducts(message: types.Message):
    await message.answer("Вибери:", reply_markup=duct_menu)

@dp.message_handler(lambda m: m.text == "🔩 Фітинги")
async def fittings(message: types.Message):
    await message.answer("Вибери:", reply_markup=fitting_menu)

@dp.message_handler(lambda m: m.text == "⬅️ Назад")
async def back(message: types.Message):
    await message.answer("Меню:", reply_markup=main_menu)

# --- ВИБІР ---
@dp.message_handler(lambda m: m.text in [
    "Ø100","Ø125","Ø160","Ø200",
    "200x100","300x150","400x200"
])
async def choose_duct(message: types.Message):
    user_state[message.from_user.id] = ("duct", message.text)
    await message.answer(f"Скільки метрів {message.text}?")

@dp.message_handler(lambda m: m.text in [
    "Коліно 90°","Коліно 45°","Трійник","Перехід","Заглушка"
])
async def choose_fitting(message: types.Message):
    user_state[message.from_user.id] = ("fitting", message.text)
    await message.answer(f"Скільки штук {message.text}?")

# --- РОЗРАХУНКИ ---
def calculate_total_meters(items):
    total = 0
    for name, qty in items:
        if "м" in qty:
            total += float(qty.replace(" м", ""))
    return total

def evaluate(workers, total):
    people = len(workers["names"])
    per_person = total / people if people else 0

    if per_person >= 10:
        return "Добре"
    elif per_person >= 7:
        return "Задовільно"
    else:
        return "Погано"

# --- PDF ---
def create_pdf(data, filename):
    doc = SimpleDocTemplate(filename)
    styles = getSampleStyleSheet()

    content = []

    date_str = datetime.now().strftime("%d.%m.%Y")
    act_number = db["counter"]
    db["counter"] += 1
    save_db(db)

    # Заголовок
    content.append(Paragraph(f"АКТ №{act_number}", styles['Title']))
    content.append(Paragraph("виконаних робіт", styles['Title']))
    content.append(Spacer(1, 10))

    content.append(Paragraph(f"Об'єкт: {data['object']}", styles['Normal']))
    content.append(Paragraph(f"Замовник: {data['client']}", styles['Normal']))
    content.append(Paragraph(f"Адреса: {data['address']}", styles['Normal']))
    content.append(Paragraph(f"Дата: {date_str}", styles['Normal']))
    content.append(Spacer(1, 10))

    # Таблиця
    table_data = [["№", "Найменування", "Кількість"]]
    for i, (name, qty) in enumerate(data["items"], start=1):
        table_data.append([str(i), name, qty])

    table = Table(table_data, colWidths=[40, 300, 100])
    table.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
        ('ALIGN', (0,0), (-1,-1), 'CENTER')
    ]))

    content.append(table)
    content.append(Spacer(1, 20))

    # Працівники
    workers = data["workers"]
    names = ", ".join(workers["names"])
    hours = workers["hours"]

    total_m = calculate_total_meters(data["items"])
    rating = evaluate(workers, total_m)

    content.append(Paragraph(f"Працівники: {names}", styles['Normal']))
    content.append(Paragraph(f"Години: {hours}", styles['Normal']))
    content.append(Paragraph(f"Загальний метраж: {total_m} м", styles['Normal']))
    content.append(Paragraph(f"Оцінка: {rating}", styles['Normal']))

    content.append(Spacer(1, 20))
    content.append(Paragraph("Підпис: ____________", styles['Normal']))

    doc.build(content)

# --- ГЕНЕРАЦІЯ ---
@dp.message_handler(lambda m: m.text == "🧾 Згенерувати акт")
async def generate(message: types.Message):
    user_id = message.from_user.id
    data = user_data.get(user_id)

    if not data or not data["items"]:
        await message.answer("❌ Немає даних")
        return

    filename = f"act_{user_id}.pdf"
    create_pdf(data, filename)

    with open(filename, "rb") as file:
        await message.answer_document(file)

    user_data[user_id] = {"items": []}

# --- ЗАПУСК ---
if __name__ == "__main__":
    executor.start_polling(dp)