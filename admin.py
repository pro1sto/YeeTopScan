import os
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def is_admin(user_id: int) -> bool:
    raw = os.getenv("ADMIN_IDS", "")
    try:
        return int(user_id) in {int(x.strip()) for x in raw.split(",") if x.strip()}
    except ValueError:
        return False

def admin_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚙️ Фильтры и интервал", callback_data="admin:settings")],
        [InlineKeyboardButton(text="📈 Статистика", callback_data="admin:stats")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="top")]
    ])

def settings_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Интервал: 6 ч", callback_data="set:scan_interval_hours:6"),
         InlineKeyboardButton(text="Интервал: 12 ч", callback_data="set:scan_interval_hours:12")],
        [InlineKeyboardButton(text="Мин. Score: 70", callback_data="set:min_score:70"),
         InlineKeyboardButton(text="Мин. Score: 80", callback_data="set:min_score:80")],
        [InlineKeyboardButton(text="Мин. PnL: $10k", callback_data="set:min_pnl_30d:10000"),
         InlineKeyboardButton(text="Мин. PnL: $25k", callback_data="set:min_pnl_30d:25000")],
        [InlineKeyboardButton(text="Мин. сделок: 30", callback_data="set:min_trades:30"),
         InlineKeyboardButton(text="Мин. сделок: 50", callback_data="set:min_trades:50")],
        [InlineKeyboardButton(text="⬅️ Админ-панель", callback_data="admin")]
    ])

def format_settings(settings):
    return ("⚙️ <b>Настройки фильтров</b>\n"
            f"Интервал: {settings.get('scan_interval_hours')} ч\n"
            f"Мин. PnL за 30д: ${float(settings.get('min_pnl_30d',0)):,.0f}\n"
            f"Мин. закрытых сделок: {settings.get('min_trades')}\n"
            f"Мин. Hunter Score: {settings.get('min_score')}\n\n"
            "Пороговые значения сохраняются в SQLite.")
