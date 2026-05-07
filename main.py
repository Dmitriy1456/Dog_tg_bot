import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
import requests
import sqlite3
import random, string
import urllib3
import os
from dotenv import load_dotenv


load_dotenv()
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN")
DOG_API_KEY = os.getenv("DOG_API_KEY")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

bot = telebot.TeleBot(TG_BOT_TOKEN)

DOG_NAMES = [
    "Арчи", "Белла", "Джек", "Луна", "Чарли", "Дейзи", "Макс", "Молли",
    "Рекс", "Лола", "Зевс", "Оливка", "Кекс", "Пиксель", "Тедди", "Марс",
    "Бруно", "Кокос", "Рокси", "Симба", "Локи", "Майло", "Печенька"
]

# --- БАЗА ДАННЫХ ---
conn = sqlite3.connect('panin_dogs.db', check_same_thread=False)
cursor = conn.cursor()

def get_id():
    ID = ""
    for i in range(0, 6):
        if random.random() > 0.5:
            ID += random.choice(string.ascii_uppercase)
        else:
            ID += random.choice(string.digits)
    return ID

def init_db():
    """База данных"""
    cursor.execute('''CREATE TABLE IF NOT EXISTS favorites (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        image_url TEXT,
                        name TEXT,
                        dog_id TEXT)''')
    conn.commit()


init_db()


def get_ai_description(image_url):
    """Интеграция ИИ и промт"""
    try:
        prompt = (
            f"Identify the dog color in this image: {image_url}. "
            "Then give 4 care tips in RUSSIAN. "
            "IMPORTANT: Do not use any Markdown formatting like asterisks (**), hashtags (#), or bold text. "
            "Output only clean, plain text. Use '-' or '•' for lists. "
            "Structure: Color on the first lines, then tips."
        )
        api_url = f"https://text.pollinations.ai/{prompt}?model=openai&seed=42"

        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(api_url, headers=headers, verify=False, timeout=20)

        if response.status_code == 200:
            text = response.text
            if "я не могу" in text.lower() or "извините" in text.lower() or "sorry" in text.lower():
                return "🐶 На фото прекрасная собака! К сожалению, ИИ временно не может распознать породу по ссылке.\n\n📝 Общий совет: Уделяйте время играм и качественному питанию!"

            return text
        return "🐾 Собачка слишком стеснительная для ИИ."

    except Exception as e:
        print(f"Ошибка: {e}")
        return "🐾 Не удалось связаться с кинологом."


def fetch_random_dog():
    """Даём случайное имя и формируем id"""
    headers = {'x-api-key': DOG_API_KEY}
    url = 'https://api.thedogapi.com/v1/images/search'
    try:
        response = requests.get(url, headers=headers).json()
        if response:
            name_base = random.choice(DOG_NAMES)
            d_id = get_id()
            return {
                'image_url': response[0]['url'],
                'name': f"{name_base}\n💳ID: {d_id}",  # Формат Имя_ID
                'dog_id': d_id
            }
    except Exception as e:
        print(f"Ошибка API: {e}")
    return None


user_states = {}
sticker_messages = {}


def get_main_menu_kb():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(KeyboardButton("🔍 Поиск..."), KeyboardButton("🗂️ Библиотека"))
    kb.row(KeyboardButton("⚙️ Помощь"))
    return kb


def send_search_dog(chat_id, user_id):
    """Основное сообщение с собаками"""
    if user_id in sticker_messages:
        try:
            bot.delete_message(chat_id, sticker_messages[user_id])
        except:
            pass

    dog = fetch_random_dog()
    if not dog:
        bot.send_message(chat_id, "Ой! Собаки разбежались.")
        return

    user_states[user_id] = {'current_search_dog': dog}

    inline_kb = InlineKeyboardMarkup()
    inline_kb.row(
        InlineKeyboardButton("🔥 В Избранное", callback_data="search_like"),
        InlineKeyboardButton("➥ Дальше", callback_data="search_skip")
    )

    msg_sticker = bot.send_sticker(chat_id, "CAACAgIAAxkBAANuaeS-qVKrgX-4D0lDLbqaDm7r-ZUAAiUtAAIDT0hLbMj42yHFl8g7BA")
    sticker_messages[user_id] = msg_sticker.message_id

    bot.send_photo(chat_id, dog['image_url'], caption=f"✨Встречай: {dog['name']}", reply_markup=inline_kb)


def show_library_list(chat_id, user_id):
    """Информация в базе данных"""
    cursor.execute("SELECT id, dog_id FROM favorites WHERE user_id = ?", (user_id,))
    dogs = cursor.fetchall()

    if not dogs:
        bot.send_message(chat_id, "📂 Библиотека пуста. Поставь кому-нибудь лайк!", reply_markup=get_main_menu_kb())
        return

    inline_kb = InlineKeyboardMarkup()
    for db_id, dog_id in dogs:
        btn_view = InlineKeyboardButton(f"🐶 {dog_id}", callback_data=f"lib_view_{db_id}")
        btn_del = InlineKeyboardButton("❌", callback_data=f"lib_del_{db_id}")
        inline_kb.row(btn_view, btn_del)

    if user_id in sticker_messages:
        try:
            bot.delete_message(chat_id, sticker_messages[user_id])
        except:
            pass

    bot.send_message(chat_id, " 💌 Твои любимчики (нажми для анализа):", reply_markup=inline_kb)
    msg_sticker = bot.send_sticker(chat_id, "CAACAgIAAxkBAANyaeS_ar7MFj7eR9NHTFaIx8DxaBwAAjUtAAJuAyhKJj5vDlhJ77c7BA")
    sticker_messages[user_id] = msg_sticker.message_id


def show_detailed_dog(chat_id, user_id, db_id):
    if user_id in sticker_messages:
        try:
            bot.delete_message(chat_id, sticker_messages[user_id])
        except:
            pass

    msg_sticker = bot.send_sticker(chat_id, "CAACAgIAAxkBAANsaeS-Uw2mixOogEbhXM4yMDzqFzEAAsM9AALMEylKhQ_NmhqKA0Y7BA")
    sticker_messages[user_id] = msg_sticker.message_id

    cursor.execute("SELECT id, image_url, name FROM favorites WHERE id = ? AND user_id = ?", (db_id, user_id))
    dog = cursor.fetchone()

    if not dog:
        bot.send_message(chat_id, "Собака не найдена.")
        return

    db_id, image_url, name = dog
    bot.send_chat_action(chat_id, 'upload_photo')

    ai_response = get_ai_description(image_url)
    full_caption = f"👤 Кличка: {name}\n\n📝 Справка от ИИ:\n{ai_response}"

    if len(full_caption) > 1024:
        caption = full_caption[:1020] + "..."
    else:
        caption = full_caption

    inline_kb = InlineKeyboardMarkup()
    inline_kb.add(InlineKeyboardButton("🗑️ Удалить", callback_data=f"detail_del_{db_id}"))

    bot.send_photo(chat_id, image_url, caption=caption, reply_markup=inline_kb)


@bot.message_handler(commands=['start'])
def start_cmd(message):
    bot.send_message(message.chat.id,
                     "Привет! Этот бот позволит тебе посмотреть разных собачек. Если возникнуь вопросы по работе используй [/help]",
                     reply_markup=get_main_menu_kb())

@bot.message_handler(commands=['help'])
def help_cmd(message):
    bot.send_message(message.chat.id,
                     """
📌<b>Функционал бота:</b>
    🏁<b>/start</b> - для начала работы.
    
    
    ℹ️<b>Бот будет отправлять фото собак.</b>
        <i>✅Если изображение понравилось, его можно добавить в избранное.
        После этого собака появится в каталоге библиотеки.
        У каждой собаки есть ID вида (1B2C3D).
        
        ❌Если изображение не понравилось, то можно перейти к следующему.</i>
        
        
    📋<b>Для поиска уже понравившихся собак можно отправить в чат ID собаки или зайти в каталог библиотеки.</b>
    
    
    📓<b>Как работает библиотека?</b>
        <i>🆔Если пользователь добавлял в каталог собак, то он может запросить информацию о собаке (Фото, ID, справка от ИИ).
        
        🗑️Также из каталога можно удалить ранее сохранённые записи.</i>
                     """,
                     parse_mode="HTML",
                     reply_markup=get_main_menu_kb())


@bot.message_handler(func=lambda m: True)
def handle_text(message):
    user_id = message.from_user.id
    text = message.text

    if text == "🔍 Поиск...":
        send_search_dog(message.chat.id, user_id)
    elif text == "🗂️ Библиотека":
        show_library_list(message.chat.id, user_id)
    elif text == "⚙️ Помощь":
        bot.send_message(message.chat.id,
                         """
📌<b>Функционал бота:</b>
    🏁<b>/start</b> - для начала работы.
    
    
    ℹ️<b>Бот будет отправлять фото собак.</b>
        <i>✅Если изображение понравилось, его можно добавить в избранное.
        После этого собака появится в каталоге библиотеки.
        У каждой собаки есть ID вида (1B2C3D).
        
        ❌Если изображение не понравилось, то можно перейти к следующему.</i>
        
        
    📋<b>Для поиска уже понравившихся собак можно отправить в чат ID собаки или зайти в каталог библиотеки.</b>
    
    
    📓<b>Как работает библиотека?</b>
        <i>🆔Если пользователь добавлял в каталог собак, то он может запросить информацию о собаке (Фото, ID, справка от ИИ).
        
        🗑️Также из каталога можно удалить ранее сохранённые записи.</i>
                     """,
                         parse_mode="HTML"    )

    elif len(text) == 6:
        cursor.execute("SELECT id FROM favorites WHERE user_id = ? AND dog_id = ?", (user_id, text.upper()))
        result = cursor.fetchone()
        if result:
            show_detailed_dog(message.chat.id, user_id, result[0])
        else:
            bot.send_message(message.chat.id, "Собака с таким ID не найдена. Проверь регистр букв!")


@bot.callback_query_handler(func=lambda call: True)
def handle_query(call):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    data = call.data

    if user_id in sticker_messages:
        try:
            bot.delete_message(chat_id, sticker_messages[user_id])
            del sticker_messages[user_id]
        except:
            pass

    if data == "search_like":
        dog = user_states.get(user_id, {}).get('current_search_dog')
        if dog:
            cursor.execute("INSERT INTO favorites (user_id, image_url, name, dog_id) VALUES (?, ?, ?, ?)",
                           (user_id, dog['image_url'], dog['name'], dog['dog_id']))
            conn.commit()
        bot.delete_message(chat_id, call.message.message_id)
        send_search_dog(chat_id, user_id)

    elif data == "search_skip":
        bot.delete_message(chat_id, call.message.message_id)
        send_search_dog(chat_id, user_id)

    # Просмотр детальной инфы (анализ ИИ)
    elif data.startswith("lib_view_"):
        # Удаляем список, чтобы не забивать чат, и показываем карточку
        bot.delete_message(chat_id, call.message.message_id)
        show_detailed_dog(chat_id, user_id, data.split("_")[2])

    # Твоя обновленная логика удаления
    elif data.startswith("lib_del_") or data.startswith("detail_del_"):
        # Извлекаем ID из callback_data
        parts = data.split("_")
        db_id = parts[2]

        # Удаляем из базы
        cursor.execute("DELETE FROM favorites WHERE id = ? AND user_id = ?", (db_id, user_id))
        conn.commit()

        bot.answer_callback_query(call.id, "Удалено 🗑")

        bot.delete_message(chat_id, call.message.message_id)

        if "lib_del" in data:
            # Если удалили через крестик в списке — ПЕРЕЗАГРУЖАЕМ СПИСОК
            show_library_list(chat_id, user_id)
        else:
            # Если удалили из детального просмотра (где ИИ) — ИДЕМ В ПОИСК
            send_search_dog(chat_id, user_id)


print("Бот запущен и готов к поиску по ID...")
bot.infinity_polling()