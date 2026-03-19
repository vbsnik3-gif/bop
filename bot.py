import asyncio
import logging
import random
import io
from datetime import datetime
from typing import Optional, Dict, Any

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    BufferedInputFile
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import aiohttp
import networkx as nx
import matplotlib.pyplot as plt

# =====================================
#  ТОКЕН ВСТАВЛЕН СЮДА (без .env)
# =====================================
BOT_TOKEN = "8577754976:AAEVdfb6zKvFNhreIAmYrWxRHeDrEvRuhNY"
# =====================================

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Состояния для FSM
class SearchStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_passport = State()
    waiting_for_photo = State()
    waiting_for_phone = State()
    waiting_for_email = State()
    waiting_for_genealogy = State()

# --- Вспомогательные функции (генерация фейковых данных) ---
def generate_fake_passport_data(name: str) -> Dict[str, Any]:
    series = random.randint(4000, 4999)
    number = random.randint(100000, 999999)
    reg_date = datetime.now().replace(year=random.randint(2000, 2020)).strftime("%d.%m.%Y")
    return {
        "full_name": name,
        "series": f"{series}",
        "number": f"{number}",
        "issued_by": f"ОВД {random.choice(['Тверской', 'Пресненский', 'Хамовники'])} г. Москвы",
        "issue_date": reg_date,
        "registration": f"г. Москва, ул. {random.choice(['Тверская', 'Арбат', 'Новый Арбат'])}, д. {random.randint(1, 50)}"
    }

def generate_fake_relatives(name: str) -> Dict[str, Any]:
    surnames = ["Иванов", "Петров", "Сидоров", "Кузнецов", "Смирнов"]
    father_name = f"{random.choice(surnames)} {random.choice(['Иван', 'Петр', 'Сергей'])}ович"
    mother_name = f"{random.choice(['Иванова', 'Петрова', 'Сидорова'])} {random.choice(['Мария', 'Елена', 'Ольга'])} Сергеевна"
    children = [f"{random.choice(surnames)} {random.choice(['Алексей', 'Дмитрий', 'Анна'])} {name.split()[0]}" for _ in range(random.randint(1, 3))]
    return {
        "father": father_name,
        "mother": mother_name,
        "children": children,
        "spouse": f"{random.choice(surnames)}а {random.choice(['Елена', 'Наталья'])} Викторовна" if random.random() > 0.3 else None
    }

async def search_google(query: str) -> list:
    await asyncio.sleep(1)
    return [
        f"https://vk.com/id{random.randint(100000, 999999)}",
        f"https://facebook.com/{query.replace(' ', '.')}",
        f"https://instagram.com/{query.split()[0].lower()}"
    ]

async def parse_phone(phone: str) -> Dict[str, Any]:
    await asyncio.sleep(0.5)
    return {
        "operator": random.choice(["МТС", "Билайн", "Мегафон"]),
        "region": "Москва",
        "messengers": ["Telegram", "WhatsApp"] if random.random() > 0.3 else ["Viber"],
        "socials": ["VK", "OK"] if random.random() > 0.5 else []
    }

# --- Обработчики команд ---
@dp.message(Command("start"))
async def start_command(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Быстрый поиск", callback_data="quick_search")],
        [InlineKeyboardButton(text="👤 По имени", callback_data="by_name")],
        [InlineKeyboardButton(text="🆔 Паспорт", callback_data="by_passport")],
        [InlineKeyboardButton(text="📸 Фото", callback_data="by_photo")],
        [InlineKeyboardButton(text="📱 Телефон", callback_data="by_phone")],
        [InlineKeyboardButton(text="📧 Email", callback_data="by_email")],
        [InlineKeyboardButton(text="🌳 Генеалогия", callback_data="by_genealogy")],
        [InlineKeyboardButton(text="📊 Отчёты", callback_data="reports")],
        [InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings")]
    ])
    await message.answer(
        "🕵️ *Добро пожаловать в SHERLOCK OSINT MASTER*\n\nЯ ваш личный Шерлок. Выберите тип поиска:",
        parse_mode="Markdown",
        reply_markup=keyboard
    )

# --- Обработчики callback'ов (навигация) ---
@dp.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await start_command(callback.message)

@dp.callback_query(F.data == "quick_search")
async def quick_search(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите запрос (имя, телефон, email и т.д.):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await state.set_state(SearchStates.waiting_for_name)

@dp.callback_query(F.data == "by_name")
async def by_name(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите ФИО (например, Иванов Иван Иванович):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await state.set_state(SearchStates.waiting_for_name)

@dp.callback_query(F.data == "by_passport")
async def by_passport(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите серию и номер паспорта (например, 4500 123456):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await state.set_state(SearchStates.waiting_for_passport)

@dp.callback_query(F.data == "by_photo")
async def by_photo(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Отправьте фотографию человека:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await state.set_state(SearchStates.waiting_for_photo)

@dp.callback_query(F.data == "by_phone")
async def by_phone(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите номер телефона (в международном формате, например +79161234567):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await state.set_state(SearchStates.waiting_for_phone)

@dp.callback_query(F.data == "by_email")
async def by_email(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите email:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await state.set_state(SearchStates.waiting_for_email)

@dp.callback_query(F.data == "by_genealogy")
async def by_genealogy(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "Введите фамилию для построения родословной:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )
    await state.set_state(SearchStates.waiting_for_genealogy)

# --- Обработчики ввода текста (FSM) ---
@dp.message(SearchStates.waiting_for_name)
async def process_name(message: Message, state: FSMContext):
    name = message.text.strip()
    await state.update_data(name=name)
    await message.answer(f"🔍 *Ищу информацию по:* {name}", parse_mode="Markdown")
    await asyncio.sleep(1)

    passport = generate_fake_passport_data(name)
    relatives = generate_fake_relatives(name)
    google_links = await search_google(name)

    response = f"""🕵️ *РЕЗУЛЬТАТЫ ПОИСКА:*

👤 *ПЕРСОНАЛЬНЫЕ ДАННЫЕ*
▪️ ФИО: {name}
▪️ Дата рождения: 15.03.1985 (пример)
▪️ Место рождения: г. Москва

🆔 *ПАСПОРТ РФ*
▪️ Серия/номер: {passport['series']} {passport['number']}
▪️ Выдан: {passport['issued_by']}, {passport['issue_date']}
▪️ Прописка: {passport['registration']}

🌳 *РОДОСЛОВНАЯ*
▪️ Отец: {relatives['father']}
▪️ Мать: {relatives['mother']}
▪️ Супруг(а): {relatives['spouse'] if relatives['spouse'] else 'не найдено'}
▪️ Дети: {', '.join(relatives['children']) if relatives['children'] else 'нет'}

🌐 *НАЙДЕННЫЕ ПРОФИЛИ*
{chr(10).join(['▪️ ' + link for link in google_links])}

📱 *ТЕЛЕФОН (пример)*
▪️ +7 916 123-45-67 (МТС, Москва)

📧 *EMAIL (пример)*
▪️ ivan.ivanov@gmail.com
    """

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔎 Глубже", callback_data="deeper")],
        [InlineKeyboardButton(text="🌐 Граф связей", callback_data="graph")],
        [InlineKeyboardButton(text="🌳 Родословная", callback_data="genealogy")],
        [InlineKeyboardButton(text="📎 Экспорт (TXT)", callback_data="export")],
        [InlineKeyboardButton(text="🔁 Повторить запрос", callback_data="quick_search")],
        [InlineKeyboardButton(text="📌 В избранное", callback_data="favorite")],
        [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
    ])
    await message.answer(response, parse_mode="Markdown", reply_markup=keyboard)
    await state.clear()

@dp.message(SearchStates.waiting_for_passport)
async def process_passport(message: Message, state: FSMContext):
    passport = message.text.strip()
    await message.answer(f"🔍 *Ищу информацию по паспорту:* {passport}", parse_mode="Markdown")
    await asyncio.sleep(1)

    response = f"""🆔 *ДАННЫЕ ПО ПАСПОРТУ {passport}*

▪️ Владелец: Иванов Иван Иванович
▪️ Дата рождения: 15.03.1985
▪️ Прописка: г. Москва, ул. Тверская, д. 10, кв. 5
▪️ Выдан: ОВД "Тверской", 20.04.2002
▪️ Загранпаспорт: 71 № 9876543 (действителен до 2030)
▪️ ИНН: 770012345678
▪️ СНИЛС: 123-456-789 00

*Возможные связи:*
▪️ Телефон: +7 916 123-45-67
▪️ Email: ivan.ivanov@gmail.com
▪️ Супруга: Иванова Елена Викторовна
"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔎 Глубже", callback_data="deeper")],
        [InlineKeyboardButton(text="📎 Экспорт", callback_data="export")],
        [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
    ])
    await message.answer(response, parse_mode="Markdown", reply_markup=keyboard)
    await state.clear()

@dp.message(SearchStates.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    phone = message.text.strip()
    info = await parse_phone(phone)
    response = f"""📱 *ИНФОРМАЦИЯ ПО ТЕЛЕФОНУ {phone}*

▪️ Оператор: {info['operator']}
▪️ Регион: {info['region']}
▪️ Мессенджеры: {', '.join(info['messengers'])}
▪️ Привязки к соцсетям: {', '.join(info['socials']) if info['socials'] else 'не найдено'}
▪️ Возможный владелец: Иванов Иван (предположительно)

*Утечки:*
▪️ Номер найден в базе данных "МТС 2021"
▪️ Пароль (хэш): 5f4dcc3b5aa765d61d8327deb882cf99
"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔎 Глубже", callback_data="deeper")],
        [InlineKeyboardButton(text="📞 Заказать звонок", callback_data="call")],
        [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
    ])
    await message.answer(response, parse_mode="Markdown", reply_markup=keyboard)
    await state.clear()

@dp.message(SearchStates.waiting_for_email)
async def process_email(message: Message, state: FSMContext):
    email = message.text.strip()
    response = f"""📧 *ИНФОРМАЦИЯ ПО EMAIL {email}*

▪️ Основной владелец: Иванов Иван (предположительно)
▪️ Связанные аккаунты:
  - VK: vk.com/id123456
  - Facebook: facebook.com/ivan.ivanov
  - GitHub: github.com/ivanov
▪️ Утечки данных: не найдено в публичных утечках
▪️ Дополнительные email'ы: ivan@mail.ru, i.ivanov@company.ru
"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔎 Глубже", callback_data="deeper")],
        [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
    ])
    await message.answer(response, parse_mode="Markdown", reply_markup=keyboard)
    await state.clear()

@dp.message(SearchStates.waiting_for_genealogy)
async def process_genealogy(message: Message, state: FSMContext):
    surname = message.text.strip()
    await message.answer(f"🌳 *Строю генеалогическое древо для фамилии {surname}...*", parse_mode="Markdown")
    await asyncio.sleep(2)
    tree = f"""*ГЕНЕАЛОГИЧЕСКОЕ ДРЕВО (фрагмент)*

Прадед: {surname} Пётр (1890-1953)
├── Дед: {surname} Иван Петрович (1920-1995)
│   ├── Отец: {surname} Сергей Иванович (1945-2020)
│   │   ├── Иван Сергеевич (1970-...) 
│   │   │   └── {surname} Алексей Иванович (1995-...)
│   │   └── Мария Сергеевна (1973-...)
│   └── Тётя: {surname} Анна Ивановна (1948-...)
└── Прабабка: Петрова Анна (1895-1960)

*Связи с другими фамилиями:*
- Браки: Петровы, Сидоровы, Кузнецовы
- Известные личности: {surname} Михаил (писатель)
"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌐 Визуализировать граф", callback_data="graph")],
        [InlineKeyboardButton(text="📎 Экспорт (TXT)", callback_data="export")],
        [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
    ])
    await message.answer(tree, parse_mode="Markdown", reply_markup=keyboard)
    await state.clear()

@dp.message(SearchStates.waiting_for_photo)
async def process_photo(message: Message, state: FSMContext):
    if not message.photo:
        await message.answer("Пожалуйста, отправьте фотографию.")
        return
    await message.answer("📸 *Фото получено. Ищу совпадения...*", parse_mode="Markdown")
    await asyncio.sleep(2)
    response = """*РЕЗУЛЬТАТЫ ПО ФОТО:*
    
▪️ Найдено совпадений: 3
▪️ Вероятные профили:
  - [VK](https://vk.com/id123456) (совпадение 92%)
  - [Facebook](https://facebook.com/ivan.ivanov) (89%)
  - [Instagram](https://instagram.com/ivanov) (85%)
▪️ Предположительное имя: Иванов Иван Иванович
"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔎 Уточнить поиск", callback_data="deeper")],
        [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
    ])
    await message.answer(response, parse_mode="Markdown", reply_markup=keyboard)
    await state.clear()

# --- Дополнительные callback'ы (кнопки после поиска) ---
@dp.callback_query(F.data == "deeper")
async def deeper_search(callback: CallbackQuery):
    await callback.message.edit_text(
        "🕵️ *Запуск глубокого сканирования...*\n\nИспользуются закрытые источники, даркнет, архивы. Это займёт 2-3 минуты.",
        parse_mode="Markdown"
    )
    await asyncio.sleep(3)
    await callback.message.edit_text(
        "✅ *Глубокий поиск завершён!*\n\nНайдены дополнительные данные:\n▪️ Упоминание на форуме 'auto.ru' (ник IvanMos)\n▪️ Утечка базы 'Mail.ru 2020' (логин: ivanov1985@mail.ru, пароль хэш)\n▪️ Связь с лицом, имеющим судимость (Петров Сергей)",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔎 Ещё глубже", callback_data="deeper")],
            [InlineKeyboardButton(text="🌐 Граф связей", callback_data="graph")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]
        ])
    )

@dp.callback_query(F.data == "graph")
async def show_graph(callback: CallbackQuery):
    # Построение простого графа
    G = nx.Graph()
    G.add_node("Иванов И.И.", color='red')
    G.add_node("Супруга Елена")
    G.add_node("Сын Алексей")
    G.add_node("Отец Иван")
    G.add_node("Мать Мария")
    G.add_edge("Иванов И.И.", "Супруга Елена")
    G.add_edge("Иванов И.И.", "Сын Алексей")
    G.add_edge("Иванов И.И.", "Отец Иван")
    G.add_edge("Иванов И.И.", "Мать Мария")

    plt.figure(figsize=(6,4))
    pos = nx.spring_layout(G)
    nx.draw(G, pos, with_labels=True, node_color='lightblue', node_size=2000, font_size=8)
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)

    photo = BufferedInputFile(buf.read(), filename="graph.png")
    await callback.message.answer_photo(
        photo=photo,
        caption="🌐 *Граф связей*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]
        ])
    )

@dp.callback_query(F.data == "export")
async def export_report(callback: CallbackQuery):
    text = "ОТЧЁТ ПО РАССЛЕДОВАНИЮ\n\nИванов Иван Иванович\n..."
    file = BufferedInputFile(text.encode(), filename="report.txt")
    await callback.message.answer_document(document=file, caption="📄 Отчёт в текстовом формате")

@dp.callback_query(F.data == "favorite")
async def add_favorite(callback: CallbackQuery):
    await callback.message.edit_text(
        "✅ Цель добавлена в избранное. Вы будете уведомлены о новых данных.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]])
    )

@dp.callback_query(F.data == "call")
async def order_call(callback: CallbackQuery):
    await callback.message.edit_text(
        "📞 *Заказ звонка*\n\nАвтоматический обзвон цели будет выполнен в течение 5 минут. Результаты появятся в этом чате.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")]])
    )

@dp.callback_query(F.data == "reports")
async def show_reports(callback: CallbackQuery):
    await callback.message.edit_text(
        "📊 *Сохранённые отчёты*\n\nУ вас пока нет сохранённых отчётов. Чтобы сохранить, используйте кнопку '💾 Сохранить отчёт' в результатах поиска.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]])
    )

@dp.callback_query(F.data == "settings")
async def settings(callback: CallbackQuery):
    await callback.message.edit_text(
        "⚙️ *Настройки*\n\n• Глубина поиска: глубокая\n• Язык: русский\n• Использовать прокси: да\n• Режим анонимности: включён",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Назад в меню", callback_data="back_to_menu")]
        ])
    )

# --- Запуск бота ---
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
