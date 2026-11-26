import logging
import sqlite3
import csv
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackContext, ConversationHandler

# Настройка логирования
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# Создание или подключение к базе данных SQLite
def create_connection():
    conn = sqlite3.connect("events.db")
    return conn

# Создание таблицы для хранения событий
def create_table():
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            description TEXT,
            date TEXT,
            reminder_set INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

# Основное меню с кнопками
def main_menu():
    keyboard = [
        ["Создать событие", "Показать события"],
        ["Редактировать событие", "Удалить событие"],
        ["Напоминание", "Поиск событий"],
        ["Экспорт событий"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# Команда /start
async def start(update: Update, context: CallbackContext) -> None:
    await update.message.reply_text(
        "Привет! Я — ваш помощник для управления событиями. Выберите действие из меню ниже:",
        reply_markup=main_menu()
    )

# Показ всех событий
async def show_events(update: Update, context: CallbackContext) -> None:
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, date FROM events")
    events = cursor.fetchall()
    conn.close()

    if not events:
        await update.message.reply_text("Нет доступных событий.", reply_markup=main_menu())
    else:
        event_list = "\n".join([f"{event[0]}. {event[1]} (Дата: {event[2]})" for event in events])
        keyboard = [
            [f"Редактировать {event[0]}" for event in events],
            [f"Удалить {event[0]}" for event in events]
        ]
        keyboard.append(["Назад"])
        await update.message.reply_text(f"Ваши события:\n{event_list}\n\nВыберите действие для события:", reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))

# Создание события
async def create_event(update: Update, context: CallbackContext) -> None:
    await update.message.reply_text("Введите название события:")
    return "waiting_for_title"  # Переход к состоянию ожидания ввода названия события

# Обработка названия события
async def process_event_title(update: Update, context: CallbackContext) -> None:
    title = update.message.text
    context.user_data["title"] = title
    await update.message.reply_text("Введите описание события:")
    return "waiting_for_description"

# Обработка описания события
async def process_event_description(update: Update, context: CallbackContext) -> None:
    description = update.message.text
    context.user_data["description"] = description
    await update.message.reply_text("Введите дату события (например, 2024-12-17):")
    return "waiting_for_date"

# Обработка даты события
async def process_event_date(update: Update, context: CallbackContext) -> None:
    date = update.message.text
    context.user_data["date"] = date

    # Сохранение события в базе данных
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO events (title, description, date) VALUES (?, ?, ?)", 
                   (context.user_data["title"], context.user_data["description"], date))
    conn.commit()
    conn.close()

    await update.message.reply_text(f"Событие '{context.user_data['title']}' успешно создано!", reply_markup=main_menu())
    return ConversationHandler.END

# Экспорт событий в CSV
async def export_events(update: Update, context: CallbackContext) -> None:
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM events")
    events = cursor.fetchall()
    conn.close()

    if not events:
        await update.message.reply_text("Нет доступных событий для экспорта.", reply_markup=main_menu())
        return

    # Создание CSV-файла
    with open("events_export.csv", mode="w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["ID", "Title", "Description", "Date", "Reminder Set"])
        for event in events:
            writer.writerow(event)

    # Отправка файла пользователю
    with open("events_export.csv", "rb") as file:
        await update.message.reply_document(file, caption="Экспорт событий.")

# Удаление события
async def delete_event(update: Update, context: CallbackContext) -> None:
    event_id = update.message.text.split(" ")[-1]  # Получаем ID из текста кнопки
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events WHERE id = ?", (event_id,))
    conn.commit()

    if cursor.rowcount == 0:
        await update.message.reply_text(f"Событие с ID {event_id} не найдено.", reply_markup=main_menu())
    else:
        await update.message.reply_text(f"Событие с ID {event_id} удалено.", reply_markup=main_menu())
    
    conn.close()

# Редактирование события
async def edit_event(update: Update, context: CallbackContext) -> None:
    event_id = update.message.text.split(" ")[-1]  # Получаем ID из текста кнопки
    context.user_data["event_id"] = event_id

    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM events WHERE id = ?", (event_id,))
    event = cursor.fetchone()

    if not event:
        await update.message.reply_text(f"Событие с ID {event_id} не найдено.", reply_markup=main_menu())
        conn.close()
        return

    context.user_data["event"] = event
    await update.message.reply_text(f"Вы выбрали событие: {event[1]}.\nВведите новое название события:")
    return "waiting_for_new_title"

# Обработка нового названия для редактирования
async def process_new_title(update: Update, context: CallbackContext) -> None:
    new_title = update.message.text
    context.user_data["new_title"] = new_title
    await update.message.reply_text("Введите новое описание события:")
    return "waiting_for_new_description"

# Обработка нового описания для редактирования
async def process_new_description(update: Update, context: CallbackContext) -> None:
    new_description = update.message.text
    context.user_data["new_description"] = new_description
    await update.message.reply_text("Введите новую дату события:")
    return "waiting_for_new_date"

# Обработка новой даты для редактирования
async def process_new_date(update: Update, context: CallbackContext) -> None:
    new_date = update.message.text
    context.user_data["new_date"] = new_date

    # Обновление события в базе данных
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE events 
        SET title = ?, description = ?, date = ? 
        WHERE id = ?
    """, (context.user_data["new_title"], context.user_data["new_description"], new_date, context.user_data["event_id"]))
    conn.commit()
    conn.close()

    await update.message.reply_text(f"Событие с ID {context.user_data['event_id']} обновлено!", reply_markup=main_menu())
    return ConversationHandler.END

# Напоминание по ID
async def set_reminder(update: Update, context: CallbackContext) -> None:
    await update.message.reply_text("Введите ID события для установки напоминания:")
    return "waiting_for_reminder_id"

# Обработка ID для напоминания
async def process_reminder_id(update: Update, context: CallbackContext) -> None:
    event_id = update.message.text

    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM events WHERE id = ?", (event_id,))
    event = cursor.fetchone()

    if not event:
        await update.message.reply_text(f"Событие с ID {event_id} не найдено.", reply_markup=main_menu())
        conn.close()
        return

    # Устанавливаем напоминание для события
    cursor.execute("UPDATE events SET reminder_set = 1 WHERE id = ?", (event_id,))
    conn.commit()
    conn.close()

    await update.message.reply_text(f"Напоминание для события с ID {event_id} успешно установлено!", reply_markup=main_menu())
    return ConversationHandler.END

# Поиск событий по ID
async def search_event(update: Update, context: CallbackContext) -> None:
    await update.message.reply_text("Введите ID события для поиска:")
    return "waiting_for_search"

# Обработка поиска событий по ID
async def process_search(update: Update, context: CallbackContext) -> None:
    event_id = update.message.text
    conn = create_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, date FROM events WHERE id = ?", (event_id,))
    event = cursor.fetchone()
    conn.close()

    if not event:
        await update.message.reply_text(f"Событие с ID {event_id} не найдено.", reply_markup=main_menu())
    else:
        await update.message.reply_text(f"Результаты поиска:\nID: {event[0]}\nНазвание: {event[1]}\nДата: {event[2]}", reply_markup=main_menu())
    return ConversationHandler.END

# Основная функция
def main() -> None:
    create_table()  # Создаем таблицу при запуске

    application = Application.builder().token("7884472843:AAHive6x6w13fhY5Xli72HAmFtE7Demz16s").build()

    # Обработчики
    conversation_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            MessageHandler(filters.Regex("^Создать событие$"), create_event)  # Обработка кнопки "Создать событие"
        ],
        states={
            "waiting_for_title": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_event_title)],
            "waiting_for_description": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_event_description)],
            "waiting_for_date": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_event_date)],
            "waiting_for_new_title": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_new_title)],
            "waiting_for_new_description": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_new_description)],
            "waiting_for_new_date": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_new_date)],
            "waiting_for_reminder_id": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_reminder_id)],
            "waiting_for_search": [MessageHandler(filters.TEXT & ~filters.COMMAND, process_search)],
        },
        fallbacks=[MessageHandler(filters.Regex("^Отмена$"), start)],
    )

    application.add_handler(conversation_handler)
    application.add_handler(MessageHandler(filters.Regex("^Показать события$"), show_events))
    application.add_handler(MessageHandler(filters.Regex("^Экспорт событий$"), export_events))
    application.add_handler(MessageHandler(filters.Regex("^Удалить \\d+$"), delete_event))
    application.add_handler(MessageHandler(filters.Regex("^Редактировать \\d+$"), edit_event))
    application.add_handler(MessageHandler(filters.Regex("^Поиск событий$"), search_event))
    application.add_handler(MessageHandler(filters.Regex("^Напоминание$"), set_reminder))

    # Запуск бота
    application.run_polling()

if __name__ == "__main__":
    main()
