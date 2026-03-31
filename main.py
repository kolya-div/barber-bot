import asyncio
import logging
import time
import os
from typing import Any, Awaitable, Callable, Dict
from aiogram import Bot, Dispatcher, BaseMiddleware, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.default import DefaultBotProperties
from dotenv import load_dotenv

# .env yuklash
load_dotenv()

# Sozlamalar
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN .env faylda topilmadi!")

ADMIN_ID = int(os.getenv("ADMIN_ID", "6237727606"))
WEBSITE_URL = os.getenv("WEBSITE_URL", "chic-meerkat-17a812.netlify.app")

# Support xabarlari uchun memory
SUPPORT_MESSAGES: list[dict[str, Any]] = []


class SupportStates(StatesGroup):
    waiting_for_message = State()


class AntiSpamMiddleware(BaseMiddleware):
    def __init__(self, limit_seconds: float = 1.0):
        self.limit_seconds = limit_seconds
        self.users: Dict[int, float] = {}

    async def __call__(
            self,
            handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
            event: Message,
            data: Dict[str, Any]
    ) -> Any:
        user_id = event.from_user.id
        current_time = time.time()

        last_time = self.users.get(user_id)
        if last_time and current_time - last_time < self.limit_seconds:
            return  # Spam bloklash

        self.users[user_id] = current_time
        return await handler(event, data)


# Dispatcher
dp = Dispatcher()


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    user_name = message.from_user.full_name or "do'st"
    welcome_text = f"""✂️ Assalomu alaykum, {user_name}! ✂️

💈 Barbershopimizga xosh kelibsiz!

Bizde siz uchun:
✅ Professional shash tarzlar
✅ Qolay narxlar  
✅ Tez va sipatli xizmetler

📞 Tizimnen otiw yaki bag'laniw uchun
 tomendegi tuymeni basin!

━━━━━━━━━━━━━━━━
🇷🇺 Добро пожаловать в нашу барбершоп!"""

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🌐 Saytga o'tiw", url=WEBSITE_URL)],
            [InlineKeyboardButton(text="👤 Profil", callback_data="show_profile")],
            [InlineKeyboardButton(text="💬 Support", callback_data="start_support")],
            [InlineKeyboardButton(text="👤 Admin menen bog'laniw", url="https://t.me/MrBarslkBr")],
        ]
    )

    await message.answer(welcome_text, reply_markup=keyboard, parse_mode=None)


def get_profile_text(user_id: int, full_name: str, username: str) -> str:
    status = "👤 Paydlaniwshi"
    if user_id == ADMIN_ID:
        status = "⚡️ Admin"

    username_text = f"@{username}" if username else "joq"

    return f"""👤 Sizdin profiliniz
━━━━━━━━━━━━━━━
🆔 ID: {user_id}
👤 Ati: {full_name}
📧 Username: {username_text}
🛡 Status: {status}
━━━━━━━━━━━━━━━"""


@dp.callback_query(F.data == "show_profile")
async def show_profile_callback(callback: CallbackQuery, state: FSMContext) -> None:
    text = get_profile_text(
        callback.from_user.id,
        callback.from_user.full_name or "",
        callback.from_user.username
    )
    await callback.message.edit_text(text, parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data == "start_support")
async def start_support_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.message.edit_text("📝 Support uchun qaberinizdi jazin:")
    await state.set_state(SupportStates.waiting_for_message)
    await callback.answer()


@dp.message(SupportStates.waiting_for_message)
async def process_support_message(message: Message, state: FSMContext, bot: Bot) -> None:
    msg_data = {
        "user_id": message.from_user.id,
        "full_name": message.from_user.full_name or "Belgisiz",
        "username": message.from_user.username,
        "text": message.text or "",
        "time": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    SUPPORT_MESSAGES.append(msg_data)

    await message.answer("✅ Janaliginiz jiberildi! Tez arada juwap beremiz.")
    await state.clear()

    # Admin ga xabar yuborish
    try:
        admin_text = f"""📩 taza SMS!

👤 Kimnen: {msg_data['full_name']}
🆔 ID: {msg_data['user_id']}
📱 Username: @{msg_data['username'] or 'yoq'}
⏰ Waqit: {msg_data['time']}
💬 Janaliq: {msg_data['text']}"""

        await bot.send_message(ADMIN_ID, admin_text, parse_mode="Markdown")
    except Exception as e:
        logging.error(f"Admin ge janaliq qaber jiberildi: {e}")


@dp.message(Command("admin"))
async def admin_panel_handler(message: Message) -> None:
    if message.from_user.id != ADMIN_ID:
        return

    if not SUPPORT_MESSAGES:
        await message.answer("📭 Hazirshe janaliq joq.")
        return

    report = "📋 Aqirgi 10  support janaliq:\n\n"
    for i, m in enumerate(SUPPORT_MESSAGES[-10:], 1):
        username = f"@{m['username']}" if m['username'] else "joq"
        report += f"""{i}. 👤 {m['full_name']} ({username})
📅 {m['time']}
💬 {m['text']}
──────────────────\n"""

    await message.answer(report, parse_mode="Markdown")


@dp.message(Command("profil"))
async def command_profil_handler(message: Message) -> None:
    text = get_profile_text(
        message.from_user.id,
        message.from_user.full_name or "",
        message.from_user.username
    )
    await message.answer(text, parse_mode="Markdown")


@dp.message()
async def any_other_message_handler(message: Message) -> None:
    await message.answer("Baslaw ushin /start tuymesin basin!")


async def main() -> None:
    if not BOT_TOKEN:
        logging.error("BOT_TOKEN tawilmadi!")
        return

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=None))

    # Middleware qo'shish
    dp.message.middleware(AntiSpamMiddleware(limit_seconds=1.0))

    logging.info("Bot isledi...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    asyncio.run(main())