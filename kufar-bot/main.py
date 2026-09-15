import asyncio
import os
import logging
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from categories import CATEGORIES, category_name, all_category_keys
from database import (
    init_db, ad_exists, save_ad, touch_ad, mark_inactive_ads,
    get_average_price_and_count, get_stats, get_sale_speed, get_hot_models,
    get_price_trend, get_seller_stats, get_real_deals, get_ads_by_model,
    get_user_settings, update_user_setting, get_subscribed_users,
)
from kufar_client import KufarClient

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_TOKEN")
KUFAR_EMAIL = os.getenv("KUFAR_EMAIL", "")
KUFAR_PASSWORD = os.getenv("KUFAR_PASSWORD", "")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
kufar = KufarClient(KUFAR_EMAIL, KUFAR_PASSWORD)


# ================= ОБЛАСТИ И ГОРОДА =================

REGIONS = [
    (1, "🔵 Брестская обл."),
    (2, "🟢 Витебская обл."),
    (3, "🟡 Гомельская обл."),
    (4, "🟠 Гродненская обл."),
    (5, "🟣 Минская обл."),
    (6, "🔴 Могилёвская обл."),
    (7, "🏙 г. Минск"),
]

REGION_NAMES = {
    1: "Брестская обл.",
    2: "Витебская обл.",
    3: "Гомельская обл.",
    4: "Гродненская обл.",
    5: "Минская обл.",
    6: "Могилёвская обл.",
    7: "г. Минск",
}

CITIES = [
    "Брест", "Барановичи", "Пинск", "Кобрин",
    "Витебск", "Орша", "Новополоцк", "Полоцк",
    "Гомель", "Мозырь", "Жлобин", "Речица",
    "Гродно", "Лида", "Слоним", "Волковыск",
    "Борисов", "Жодино", "Молодечно", "Солигорск", "Слуцк", "Смолевичи", "Фаниполь",
    "Могилёв", "Бобруйск",
    "Минск",
]


# ================= REPLY-КЛАВИАТУРА =================

BTN_STATS = "📊 Статистика"
BTN_DEALS = "🔥 Сделки"
BTN_HOT = "🚀 Горячее"
BTN_SETTINGS = "⚙️ Настройки"


def reply_menu_kb() -> ReplyKeyboardMarkup:
    kb = [
        [KeyboardButton(text=BTN_STATS), KeyboardButton(text=BTN_DEALS)],
        [KeyboardButton(text=BTN_HOT), KeyboardButton(text=BTN_SETTINGS)],
    ]
    return ReplyKeyboardMarkup(
        keyboard=kb, resize_keyboard=True, is_persistent=True,
        input_field_placeholder="Выбери раздел ниже ⬇️",
    )


# ================= INLINE-КЛАВИАТУРЫ =================

def settings_kb(s: dict) -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=f"📦 Категории: {len(s['categories'])} шт.", callback_data="edit:categories")
    kb.button(text=f"🗺 Области: {len(s['regions'])} шт.", callback_data="edit:regions")
    kb.button(text=f"🏙 Города: {len(s['cities'])} шт.", callback_data="edit:cities")
    kb.button(text=f"💰 Мин. цена: {int(s['min_price'])} BYN", callback_data="edit:min_price")
    kb.button(text=f"💰 Макс. цена: {int(s['max_price'])} BYN", callback_data="edit:max_price")
    kb.button(text=f"📉 Порог выгоды: {int(s['deal_threshold'])}%", callback_data="edit:deal_threshold")
    kb.button(text=f"⭐ Мин. скор: {s['min_score']:.0f}", callback_data="edit:min_score")
    kb.button(text=f"🔋 Мин. АКБ: {int(s['min_battery'])}%", callback_data="edit:min_battery")
    kb.adjust(1, 1, 1, 1, 1, 1, 1, 1)
    return kb.as_markup()


def choice_kb(param: str, options: list, current) -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for label, value in options:
        mark = "✅ " if str(value) == str(current) else ""
        kb.button(text=f"{mark}{label}", callback_data=f"set:{param}:{value}")
    kb.button(text="⬅️ Назад", callback_data="settings")
    kb.adjust(2, 2, 2, 1)
    return kb.as_markup()


def categories_kb(selected: list) -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for key, cat in CATEGORIES.items():
        mark = "✅ " if key in selected else "▫️ "
        kb.button(text=f"{mark}{cat['name']}", callback_data=f"cat:{key}")
    kb.button(text="⬅️ Назад", callback_data="settings")
    kb.adjust(2)
    return kb.as_markup()


def regions_kb(selected: list) -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for code, name in REGIONS:
        mark = "✅ " if code in selected else "▫️ "
        kb.button(text=f"{mark}{name}", callback_data=f"reg:{code}")
    kb.button(text="⬅️ Назад", callback_data="settings")
    kb.adjust(1)
    return kb.as_markup()


def cities_kb(selected: list) -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for city in CITIES:
        mark = "✅ " if city in selected else "▫️ "
        kb.button(text=f"{mark}{city}", callback_data=f"city:{city}")
    kb.button(text="⬅️ Назад", callback_data="settings")
    kb.adjust(2)
    return kb.as_markup()


def stats_kb(stats: list) -> types.InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for s in stats[:15]:
        cat = s["category"]
        model = s["model"]
        label = f"{model} · {s['avg_price']:.0f} BYN"
        if len(label) > 60:
            label = label[:57] + "..."
        kb.button(text=label, callback_data=f"show:{cat}:{model}")
    kb.adjust(1)
    return kb.as_markup()


# ================= УТИЛИТЫ =================

def _fix_image_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    url = str(url).strip()
    if url.startswith("http://") or url.startswith("https://"):
        return url
    url = url.lstrip("/")
    return f"https://rms.kufar.by/v1/gallery/{url}"


def _format_location(location: str, region: Optional[int] = None) -> str:
    """Форматирует локацию: город, район, область."""
    if not location:
        return "🏙 <i>Город не указан</i>"

    parts = [p.strip() for p in location.split(",") if p.strip()]
    city = parts[0] if parts else ""
    district = parts[1] if len(parts) > 1 else ""

    lines = []
    if city:
        lines.append(f"🏙 <b>{city}</b>")
    if district:
        lines.append(f"📍 {district}")

    if region:
        region_name = REGION_NAMES.get(region, "")
        if region == 7 and city.lower() == "минск":
            lines.append("🇧🇾 г. Минск")
        elif region_name and city.lower() not in region_name.lower():
            lines.append(f"🇧🇾 {region_name}")

    return "\n".join(lines)


# ================= КОМАНДЫ =================

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    s = await get_user_settings(message.from_user.id)
    cats_str = ", ".join(category_name(k) for k in s["categories"]) or "—"
    regions_str = ", ".join(name.split(" ", 1)[-1] for code, name in REGIONS if code in s["regions"]) or "все"
    cities_str = ", ".join(s["cities"]) if s["cities"] else "все"
    text = (
        "👋 Привет! Слежу за выгодными предложениями на Kufar.\n\n"
        "🎛 <b>Как пользоваться:</b>\n"
        "• 📊 Статистика — цены, тренды, примеры с фото\n"
        "• 🔥 Сделки — выгодные предложения\n"
        "• 🚀 Горячее — что покупают быстрее\n"
        "• ⚙️ Настройки — фильтры\n\n"
        f"📦 Категории: {cats_str}\n"
        f"🗺 Области: {regions_str}\n"
        f"🏙 Города: {cities_str}\n"
        f"💰 Цена: {int(s['min_price'])}–{int(s['max_price'])} BYN\n\n"
        "Уведомления приходят автоматически."
    )
    await message.answer(text, reply_markup=reply_menu_kb(), parse_mode="HTML")


@dp.message(Command("menu"))
async def cmd_menu(message: types.Message):
    await message.answer("🎛 Главное меню ⬇️", reply_markup=reply_menu_kb())


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    await message.answer(
        "🎛 <b>Как пользоваться</b>\n\n"
        f"• {BTN_STATS} — цены и тренды, клик по модели покажет фото\n"
        f"• {BTN_DEALS} — выгодные предложения\n"
        f"• {BTN_HOT} — топ ликвидных моделей\n"
        f"• {BTN_SETTINGS} — категории, области, города, цена\n\n"
        "Уведомления приходят автоматически.",
        reply_markup=reply_menu_kb(), parse_mode="HTML",
    )


# ================= REPLY-КНОПКИ =================

@dp.message(F.text == BTN_STATS)
async def btn_stats(message: types.Message):
    stats = await get_stats()
    if not stats:
        await message.answer("📊 Пока нет данных. Подожди пару минут.")
        return

    speed = await get_sale_speed(days=7)
    speed_map = {(x["category"], x["model"]): x for x in speed}

    lines = ["📊 <b>Средние цены и динамика</b>\n"]
    current_cat = None
    for s in stats:
        cat = s["category"]
        if cat != current_cat:
            current_cat = cat
            lines.append(f"\n<b>{category_name(cat)}</b>")
        trend = await get_price_trend(cat, s["model"], days=7)
        trend_txt = ""
        if trend is not None:
            if trend > 2: trend_txt = f" 📈 +{trend:.0f}%"
            elif trend < -2: trend_txt = f" 📉 {trend:.0f}%"
            else: trend_txt = " ➡️"
        info = speed_map.get((cat, s["model"]))
        speed_txt = ""
        if info and info["sold_count"] > 0:
            avg_d = info["avg_days"]
            speed_txt = f" · 🏃 {info['sold_count']}п" + (f" / ~{avg_d:.0f}дн" if avg_d else "")
        lines.append(f"• {s['model']}: {s['avg_price']:.0f} BYN ({s['count']} шт.){trend_txt}{speed_txt}")

    lines.append("\n<i>👇 Клик по модели ниже — покажу фото объявлений</i>")

    await message.answer(
        "\n".join(lines),
        reply_markup=stats_kb(stats),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


@dp.message(F.text == BTN_HOT)
async def btn_hot(message: types.Message):
    hot = await get_hot_models(days=7, limit=5)
    if not hot:
        await message.answer("🚀 Пока нет данных. Нужно 2–3 дня работы бота.")
        return
    lines = ["🚀 <b>Самые ликвидные модели</b>\n"]
    for i, h in enumerate(hot, 1):
        lines.append(
            f"{i}. {category_name(h['category'])} — <b>{h['model']}</b>\n"
            f"   🏃 {h['sold_count']} прод. / 7д, ~{h['avg_days']:.1f} дн.\n"
            f"   📦 активно: {h['active_count']}"
        )
    await message.answer("\n\n".join(lines), parse_mode="HTML")


@dp.message(F.text == BTN_DEALS)
async def btn_deals(message: types.Message):
    s = await get_user_settings(message.from_user.id)
    deals = await get_real_deals(s["categories"], s["regions"], s["cities"], 5)
    if not deals:
        await message.answer("🔥 Пока нет объявлений с реальной выгодой 15%+. Попробуй позже.")
        return
    for i, d in enumerate(deals):
        caption = await _format_deal_caption_async(d)
        image = _fix_image_url(d.get("image"))
        if i == 0 and image:
            try:
                await message.answer_photo(photo=image, caption=caption, parse_mode="HTML")
                continue
            except Exception as e:
                logger.warning(f"Фото не ушло: {e} | url={image}")
        await message.answer(caption, parse_mode="HTML", disable_web_page_preview=True)


@dp.message(F.text == BTN_SETTINGS)
async def btn_settings(message: types.Message):
    s = await get_user_settings(message.from_user.id)
    cats_str = ", ".join(category_name(k) for k in s["categories"]) or "—"
    regions_str = ", ".join(name.split(" ", 1)[-1] for code, name in REGIONS if code in s["regions"]) or "все"
    cities_str = ", ".join(s["cities"]) if s["cities"] else "все"
    text = (
        "⚙️ <b>Настройки фильтра</b>\n\n"
        f"📦 Категории: {cats_str}\n"
        f"🗺 Области: {regions_str}\n"
        f"🏙 Города: {cities_str}\n\n"
        "Кликай по кнопкам ниже:"
    )
    await message.answer(text, reply_markup=settings_kb(s), parse_mode="HTML")


# ================= INLINE-КОЛБЭКИ =================

@dp.callback_query(F.data == "settings")
async def cb_settings(call: types.CallbackQuery):
    s = await get_user_settings(call.from_user.id)
    cats_str = ", ".join(category_name(k) for k in s["categories"]) or "—"
    regions_str = ", ".join(name.split(" ", 1)[-1] for code, name in REGIONS if code in s["regions"]) or "все"
    cities_str = ", ".join(s["cities"]) if s["cities"] else "все"
    text = (
        "⚙️ <b>Настройки фильтра</b>\n\n"
        f"📦 Категории: {cats_str}\n"
        f"🗺 Области: {regions_str}\n"
        f"🏙 Города: {cities_str}\n\n"
        "Кликай по кнопкам ниже:"
    )
    try:
        await call.message.edit_text(text, reply_markup=settings_kb(s), parse_mode="HTML")
    except Exception:
        await call.message.answer(text, reply_markup=settings_kb(s), parse_mode="HTML")
    await call.answer()


@dp.callback_query(F.data.startswith("edit:"))
async def cb_edit(call: types.CallbackQuery):
    param = call.data.split(":", 1)[1]
    s = await get_user_settings(call.from_user.id)

    if param == "categories":
        text = "📦 Категории (клик — вкл/выкл):"
        kb = categories_kb(s["categories"])
    elif param == "regions":
        text = "🗺 Области (клик — вкл/выкл):\n\nЕсли ничего не выбрано — вся Беларусь."
        kb = regions_kb(s["regions"])
    elif param == "cities":
        text = "🏙 Города (клик — вкл/выкл):\n\nЕсли ничего не выбрано — все города."
        kb = cities_kb(s["cities"])
    elif param == "min_price":
        text = f"💰 Мин. цена: {int(s['min_price'])} BYN"
        kb = choice_kb("min_price", [("200", 200), ("300", 300), ("500", 500), ("1000", 1000)], int(s["min_price"]))
    elif param == "max_price":
        text = f"💰 Макс. цена: {int(s['max_price'])} BYN"
        kb = choice_kb("max_price", [("2000", 2000), ("3000", 3000), ("5000", 5000), ("10000", 10000)], int(s["max_price"]))
    elif param == "deal_threshold":
        text = f"📉 Порог выгоды: {int(s['deal_threshold'])}%"
        kb = choice_kb("deal_threshold", [("10%", 10), ("15%", 15), ("20%", 20), ("25%", 25), ("30%", 30)], int(s["deal_threshold"]))
    elif param == "min_score":
        text = f"⭐ Мин. скор: {s['min_score']:.0f}"
        kb = choice_kb("min_score", [("2 (мягко)", 2), ("3 (норма)", 3), ("4 (строго)", 4), ("5 (топ)", 5)], int(s["min_score"]))
    elif param == "min_battery":
        text = f"🔋 Мин. АКБ: {int(s['min_battery'])}%"
        kb = choice_kb("min_battery", [("70%", 70), ("80%", 80), ("85%", 85), ("90%", 90)], int(s["min_battery"]))
    else:
        await call.answer("Неизвестная настройка")
        return
    try:
        await call.message.edit_text(text, reply_markup=kb)
    except Exception:
        await call.message.answer(text, reply_markup=kb)
    await call.answer()


@dp.callback_query(F.data.startswith("set:"))
async def cb_set(call: types.CallbackQuery):
    _, param, value = call.data.split(":", 2)
    if param in ("min_price", "max_price", "min_score"):
        value = float(value)
    else:
        value = int(value)
    await update_user_setting(call.from_user.id, param, value)
    await call.answer("✅ Сохранено")
    await cb_settings(call)


@dp.callback_query(F.data.startswith("cat:"))
async def cb_category_toggle(call: types.CallbackQuery):
    cat_key = call.data.split(":", 1)[1]
    s = await get_user_settings(call.from_user.id)
    cats = s["categories"]
    if cat_key in cats: cats.remove(cat_key)
    else: cats.append(cat_key)
    await update_user_setting(call.from_user.id, "categories", ",".join(cats))
    try:
        await call.message.edit_reply_markup(reply_markup=categories_kb(cats))
    except Exception:
        pass
    await call.answer(f"{'✅' if cat_key in cats else '❌'}: {category_name(cat_key)}")


@dp.callback_query(F.data.startswith("reg:"))
async def cb_region_toggle(call: types.CallbackQuery):
    code = int(call.data.split(":", 1)[1])
    s = await get_user_settings(call.from_user.id)
    regs = s["regions"]
    if code in regs: regs.remove(code)
    else: regs.append(code)
    await update_user_setting(call.from_user.id, "regions", ",".join(str(r) for r in regs))
    try:
        await call.message.edit_reply_markup(reply_markup=regions_kb(regs))
    except Exception:
        pass
    name = dict(REGIONS).get(code, str(code))
    await call.answer(f"{'✅' if code in regs else '❌'}: {name}")


@dp.callback_query(F.data.startswith("city:"))
async def cb_city_toggle(call: types.CallbackQuery):
    city = call.data.split(":", 1)[1]
    s = await get_user_settings(call.from_user.id)
    cities = s["cities"]
    if city in cities: cities.remove(city)
    else: cities.append(city)
    await update_user_setting(call.from_user.id, "cities", ",".join(cities))
    try:
        await call.message.edit_reply_markup(reply_markup=cities_kb(cities))
    except Exception:
        pass
    await call.answer(f"{'✅' if city in cities else '❌'}: {city}")


# ============ ПОКАЗ ОБЪЯВЛЕНИЙ МОДЕЛИ (С ФОТО) ============

@dp.callback_query(F.data.startswith("show:"))
async def cb_show_model(call: types.CallbackQuery):
    parts = call.data.split(":", 2)
    if len(parts) < 3:
        await call.answer("Ошибка")
        return
    _, cat, model = parts

    await call.answer("Загружаю...")

    ads = await get_ads_by_model(cat, model, limit=5)
    if not ads:
        await call.message.answer(
            f"По модели <b>{model}</b> пока нет активных объявлений.",
            parse_mode="HTML",
        )
        return

    avg, count = await get_average_price_and_count(cat, model, days=7, min_score=0)

    header = (
        f"📱 <b>{model}</b>\n"
        f"<i>{category_name(cat)}</i>"
    )
    if avg:
        header += f"\n📊 Средняя: {avg:.0f} BYN (по {count} шт.)"

    await call.message.answer(header, parse_mode="HTML")

    for ad in ads:
        extra = []
        if ad.get("condition"):
            extra.append(ad["condition"])
        if ad.get("battery"):
            extra.append(f"АКБ {ad['battery']}%")
        if ad.get("score") is not None:
            extra.append(f"скор {ad['score']:.1f}")
        extra_str = f"\n{' · '.join(extra)}" if extra else ""

        location_block = _format_location(ad.get("location", ""), ad.get("region"))

        caption = (
            f"📱 {ad['title']}{extra_str}\n"
            f"💰 <b>{ad['price']:.0f} BYN</b>\n"
            f"\n{location_block}\n\n"
            f"🔗 {ad['url']}"
        )
        if len(caption) > 1024:
            caption = caption[:1020] + "..."

        image = _fix_image_url(ad.get("image"))
        if image:
            try:
                await bot.send_photo(
                    call.from_user.id, photo=image,
                    caption=caption, parse_mode="HTML",
                )
                continue
            except Exception as e:
                logger.warning(f"Фото не отправилось: {e} | url={image}")

        try:
            await bot.send_message(
                call.from_user.id, caption, parse_mode="HTML",
                disable_web_page_preview=True,
            )
        except Exception as e:
            logger.warning(f"send fallback: {e}")


# ================= МОНИТОРИНГ =================

async def check_kufar():
    try:
        subscribers = await get_subscribed_users()
        if not subscribers:
            logger.info("[Cycle] нет пользователей — пропускаю")
            return
        active_cats = set()
        for s in subscribers:
            active_cats.update(s["categories"])
        if not active_cats:
            logger.info("[Cycle] нет категорий — пропускаю")
            return

        logger.info(f"[Cycle] старт: {len(subscribers)} пользователей, {len(active_cats)} категорий")

        all_ads = []
        for cat_key in active_cats:
            try:
                ads = await kufar.search_category(cat_key, size=40)
                all_ads.extend(ads)
            except Exception as e:
                logger.warning(f"[Kufar:{cat_key}] ошибка: {e}")

        if not all_ads:
            logger.info("[Cycle] Kufar вернул 0 объявлений")
            return

        logger.info(f"[Cycle] получено {len(all_ads)} объявлений")

        found_ids = []
        new_count = 0
        deal_count = 0

        for ad in all_ads:
            ad_id = ad["ad_id"]
            found_ids.append(ad_id)

            if await ad_exists(ad_id):
                old_price = await touch_ad(ad_id, ad["price"], ad.get("views"))
                if old_price is not None and ad["price"] < old_price:
                    await _notify_deal(ad, subscribers, category_name(ad["category"]),
                                        extra_note=f"📉 Цена снижена с {old_price:.0f} BYN")
                continue

            new_count += 1
            await save_ad(ad)

            avg, count = await get_average_price_and_count(ad["category"], ad["model"], days=7, min_score=0)
            if not avg or count < 5:
                continue

            discount = round((1 - ad["price"] / avg) * 100)

            for s in subscribers:
                if ad["category"] not in s["categories"]:
                    continue
                if s["regions"] and ad.get("region") not in s["regions"]:
                    continue
                if s["cities"]:
                    loc = (ad.get("location") or "").lower()
                    if not any(c.lower() in loc for c in s["cities"]):
                        continue
                if ad["price"] < s["min_price"] or ad["price"] > s["max_price"]:
                    continue
                if discount < s["deal_threshold"]:
                    continue
                if ad.get("score") is not None and ad["score"] < s["min_score"]:
                    continue
                if ad.get("battery") is not None and ad["battery"] < s["min_battery"]:
                    continue

                notes = []
                if ad["price"] < avg * 0.6:
                    notes.append("🚨 Цена < 60% от средней — возможен скам")

                caption = await _build_caption(ad, avg, count, discount,
                                                category_name(ad["category"]), notes)
                await _send_deal(s["user_id"], ad.get("image"), caption)
                deal_count += 1

        await mark_inactive_ads(found_ids, list(active_cats))
        logger.info(f"[Cycle] готово: новых {new_count}, уведомлений {deal_count}")
    except Exception:
        logger.exception("Ошибка в check_kufar")


async def _notify_deal(ad: dict, subscribers: list, cat_name: str, extra_note: str = ""):
    avg, count = await get_average_price_and_count(ad["category"], ad["model"], days=7, min_score=0)
    if not avg or count < 5:
        return
    discount = round((1 - ad["price"] / avg) * 100)
    for s in subscribers:
        if ad["category"] not in s["categories"]: continue
        if s["regions"] and ad.get("region") not in s["regions"]: continue
        if s["cities"]:
            loc = (ad.get("location") or "").lower()
            if not any(c.lower() in loc for c in s["cities"]): continue
        if ad["price"] < s["min_price"] or ad["price"] > s["max_price"]: continue
        if discount < s["deal_threshold"]: continue
        if ad.get("score") is not None and ad["score"] < s["min_score"]: continue
        if ad.get("battery") is not None and ad["battery"] < s["min_battery"]: continue
        notes = [extra_note] if extra_note else []
        caption = await _build_caption(ad, avg, count, discount, cat_name, notes)
        await _send_deal(s["user_id"], ad.get("image"), caption)


async def _build_caption(ad, avg, count, discount, cat_name, extra_lines=None):
    extra = []
    if ad.get("condition"): extra.append(f"✅ {ad['condition']}")
    if ad.get("battery"): extra.append(f"🔋 АКБ {ad['battery']}%")
    if ad.get("has_kit"): extra.append("📦 комплект")
    if ad.get("score") is not None: extra.append(f"⭐ скор {ad['score']:.1f}")
    extra_str = ("\n" + " · ".join(extra)) if extra else ""
    notes_str = ("\n\n" + "\n".join(extra_lines)) if extra_lines else ""

    location_block = _format_location(ad.get("location", ""), ad.get("region"))

    return (
        f"🔥 <b>Выгодное предложение!</b>\n"
        f"<i>{cat_name}</i>\n\n"
        f"📱 {ad['title']}{extra_str}\n"
        f"💰 <b>{ad['price']:.0f} BYN</b>\n"
        f"📊 Средняя: {avg:.0f} BYN (по {count} шт.)\n"
        f"📉 Выгода: <b>-{discount}%</b>"
        f"{notes_str}\n\n"
        f"{location_block}\n\n"
        f"🔗 {ad['url']}"
    )


async def _send_deal(user_id: int, image: Optional[str], caption: str):
    if len(caption) > 1024:
        caption = caption[:1020] + "..."

    image = _fix_image_url(image)
    if image:
        try:
            await bot.send_photo(user_id, photo=image, caption=caption, parse_mode="HTML")
            return
        except Exception as e:
            logger.warning(f"Фото не ушло ({user_id}): {e} | url={image}")
    try:
        await bot.send_message(user_id, caption, parse_mode="HTML", disable_web_page_preview=True)
    except Exception as e:
        logger.warning(f"send to {user_id}: {e}")


async def _format_deal_caption_async(d: dict) -> str:
    extra = []
    if d.get("condition"): extra.append(d["condition"])
    if d.get("battery"): extra.append(f"АКБ {d['battery']}%")
    extra_str = f"\n{' · '.join(extra)}" if extra else ""
    notes = []
    if d.get("last_price") and d["last_price"] > d["price"]:
        notes.append(f"📉 Было {d['last_price']:.0f}, сейчас {d['price']:.0f} BYN")
    notes_str = ("\n\n" + "\n".join(notes)) if notes else ""

    location_block = _format_location(d.get("location", ""), d.get("region"))

    return (
        f"🔥 <b>Реальная сделка</b>\n"
        f"<i>{category_name(d['category'])}</i>\n\n"
        f"📱 {d['title']}{extra_str}\n"
        f"💰 <b>{d['price']:.0f} BYN</b>\n"
        f"📊 Средняя: {d['avg']:.0f} BYN\n"
        f"📉 Выгода: <b>-{d['discount']}%</b>"
        f"{notes_str}\n\n"
        f"{location_block}\n\n"
        f"🔗 {d['url']}"
    )


# ================= ЗАПУСК =================

async def main():
    await init_db()
    await kufar.init()
    try:
        await bot.set_my_commands([
            types.BotCommand(command="start", description="🚀 Запустить"),
            types.BotCommand(command="menu", description="🎛 Меню"),
            types.BotCommand(command="help", description="❓ Справка"),
        ])
    except Exception as e:
        logger.warning(f"Команды не установились: {e}")

    scheduler = AsyncIOScheduler()
    scheduler.add_job(check_kufar, "interval", seconds=120, next_run_time=datetime.now())
    scheduler.start()

    logger.info("Бот запущен")
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown()
        await kufar.close()


if __name__ == "__main__":
    asyncio.run(main())