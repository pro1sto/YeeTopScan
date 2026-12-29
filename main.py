import asyncio
import logging
import os
from datetime import datetime, timezone

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv

from database import Database
from hyperliquid_api import HyperliquidClient
from trader_analyzer import TraderAnalyzer
from scanner import TraderScanner
from admin import is_admin, admin_keyboard, settings_keyboard, format_settings

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("trader_hunter")

TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not TOKEN:
    raise RuntimeError("Укажите BOT_TOKEN в переменных окружения или .env")

DB_PATH = os.getenv("DB_PATH", "trader_hunter.sqlite3")
SCAN_INTERVAL_HOURS = int(os.getenv("SCAN_INTERVAL_HOURS", "6"))

db = Database(DB_PATH)
api = HyperliquidClient()
analyzer = TraderAnalyzer(api)
scanner = TraderScanner(db, analyzer)
dp = Dispatcher()

def home_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏆 Лучшие трейдеры", callback_data="top")],
        [InlineKeyboardButton(text="🔎 Запустить поиск", callback_data="scan")],
        [InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="admin")]
    ])

def trader_keyboard(address: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Обновить анализ", callback_data=f"trader:{address}")],
        [InlineKeyboardButton(text="⬅️ К рейтингу", callback_data="top")]
    ])

def fmt_trader(t):
    return (
        f"🐺 <b>{t['rank']}. Hunter Score: {t['score']:.0f}/100</b>\n"
        f"<code>{t['address']}</code>\n"
        f"30д реализованный PnL: <b>${t['pnl_30d']:,.0f}</b>\n"
        f"Закрытых сделок: <b>{t['trades']}</b>\n"
        f"Win rate: <b>{t['win_rate']:.1f}%</b>\n"
        f"Оценка риска: <b>{t['risk_label']}</b>\n"
    )

@dp.message(CommandStart())
async def start(message: Message):
    db.add_user(message.from_user.id)
    await message.answer(
        "🐺 <b>TRADER HUNTER AI</b>\n"
        "Поиск и аналитика публичных трейдеров Hyperliquid.\n\n"
        "Бот оценивает историю торговли, а не обещает будущую прибыль.",
        reply_markup=home_keyboard()
    )

@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer("Используйте кнопки меню: рейтинг, поиск и (для администратора) настройки.")

@dp.callback_query(F.data == "top")
async def top_cb(callback: CallbackQuery):
    rows = db.top_traders(10)
    if not rows:
        await callback.message.edit_text("Пока нет результатов. Запустите поиск.", reply_markup=home_keyboard())
    else:
        text = "🏆 <b>ТОП TRADER HUNTER</b>\n\n"
        for i, t in enumerate(rows, 1):
            text += f"<b>{i}. {t['address'][:8]}…{t['address'][-6:]}</b> · Score {t['score']:.0f} · PnL ${t['pnl_30d']:,.0f}\n"
        text += "\nНажмите /wallet адрес для подробного анализа."
        await callback.message.edit_text(text, reply_markup=home_keyboard())
    await callback.answer()

@dp.callback_query(F.data == "scan")
async def scan_cb(callback: CallbackQuery):
    await callback.answer("Поиск запущен")
    await callback.message.answer("🔎 Собираю публичные данные Hyperliquid. Это может занять несколько минут.")
    try:
        count = await scanner.scan()
        await callback.message.answer(f"✅ Анализ завершён. Обновлено кошельков: {count}.", reply_markup=home_keyboard())
    except Exception as e:
        log.exception("scan failed")
        await callback.message.answer(f"Не удалось завершить поиск: {str(e)[:300]}")

@dp.callback_query(F.data == "admin")
async def admin_cb(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await callback.message.edit_text("⚙️ <b>Админ-панель</b>", reply_markup=admin_keyboard())
    await callback.answer()

@dp.callback_query(F.data == "admin:settings")
async def admin_settings(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await callback.message.edit_text(format_settings(db.get_settings()), reply_markup=settings_keyboard())
    await callback.answer()

@dp.callback_query(F.data.startswith("set:"))
async def set_setting(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, key, value = callback.data.split(":")
    db.set_setting(key, value)
    await callback.message.edit_text(format_settings(db.get_settings()), reply_markup=settings_keyboard())
    await callback.answer("Настройка сохранена")

@dp.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    stats = db.stats()
    await callback.message.edit_text(
        f"📈 <b>Статистика</b>\nПользователей: {stats['users']}\nКошельков в базе: {stats['traders']}\nПоследнее сканирование: {stats['last_scan'] or 'ещё не запускалось'}",
        reply_markup=admin_keyboard()
    )
    await callback.answer()

@dp.message(Command("wallet"))
async def wallet_cmd(message: Message):
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].startswith("0x") or len(parts[1]) != 42:
        await message.answer("Формат: /wallet 0x... (полный адрес кошелька)")
        return
    await message.answer("Анализирую кошелёк…")
    try:
        result = await analyzer.analyze(parts[1])
        if not result:
            await message.answer("Недостаточно публичных данных для анализа этого кошелька.")
            return
        db.save_trader(result)
        await message.answer(
            f"🐺 <b>АНАЛИЗ КОШЕЛЬКА</b>\n<code>{result['address']}</code>\n"
            f"Hunter Score: <b>{result['score']:.0f}/100</b>\n"
            f"30д PnL: <b>${result['pnl_30d']:,.2f}</b>\n"
            f"Закрытых сделок: <b>{result['trades']}</b>\n"
            f"Win rate: <b>{result['win_rate']:.1f}%</b>\n"
            f"Риск: <b>{result['risk_label']}</b>\n\n"
            "Оценка основана на доступной истории и не является гарантией будущих результатов."
        )
    except Exception as e:
        log.exception("wallet analysis failed")
        await message.answer(f"Ошибка анализа: {str(e)[:250]}")

async def scheduled_scanner():
    while True:
        try:
            log.info("Scheduled scan started")
            count = await scanner.scan()
            log.info("Scheduled scan finished: %s wallets", count)
        except Exception:
            log.exception("Scheduled scan failed")
        await asyncio.sleep(max(1, int(db.get_settings().get("scan_interval_hours", SCAN_INTERVAL_HOURS))) * 3600)

async def main():
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await db.initialize()
    asyncio.create_task(scheduled_scanner())
    try:
        await dp.start_polling(bot)
    finally:
        await api.close()
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
