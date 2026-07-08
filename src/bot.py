from __future__ import annotations

import logging
import re

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup, Update
from telegram.error import TimedOut
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from .config import load_settings
from .i18n import (
    admin_customers_menu,
    admin_menu,
    admin_orders_menu,
    admin_products_menu,
    admin_statistics_menu,
    button_regex,
    language_menu,
    main_menu,
    settings_menu,
    t,
)
from .reports import EDIT_FIELDS, list_message, normalize_edit_key, order_preview, saved_message, today_report_message
from .services import AdminService, OrderService
from .storage_factory import build_storage

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

(
    ASK_NAME,
    ASK_PHONE,
    ASK_ITEM,
    ASK_SIZE,
    ASK_COLOR,
    ASK_QUANTITY,
    ASK_AMOUNT,
    ASK_PAYMENT_STATUS,
    ASK_PAYMENT_METHOD,
    ASK_DELIVERY_STATUS,
    ASK_NOTE,
    ASK_CONFIRM,
    ASK_EDIT_KEY,
    ASK_EDIT_VALUE,
) = range(14)

ORDER_WIZARD_STEPS = [
    {"field": "Customer Name", "question_key": "ask_name", "kind": "text", "state": ASK_NAME},
    {"field": "Phone", "question_key": "ask_phone", "kind": "text", "state": ASK_PHONE},
    {"field": "Item", "question_key": "ask_item", "kind": "text", "state": ASK_ITEM},
    {"field": "Size", "question_key": "ask_size", "kind": "text", "state": ASK_SIZE},
    {"field": "Color", "question_key": "ask_color", "kind": "text", "state": ASK_COLOR},
    {"field": "Quantity", "question_key": "ask_quantity", "kind": "text", "state": ASK_QUANTITY},
    {"field": "Amount", "question_key": "ask_amount", "kind": "text", "state": ASK_AMOUNT},
    {
        "field": "Payment Status",
        "question_key": "ask_payment_status",
        "kind": "choice",
        "state": ASK_PAYMENT_STATUS,
        "choices": [["Paid", "Unpaid"], ["COD", "Deposit"]],
    },
    {
        "field": "Payment Method",
        "question_key": "ask_payment_method",
        "kind": "choice",
        "state": ASK_PAYMENT_METHOD,
        "choices": [["KPay", "Wave"], ["AYA Pay", "CB Pay"], ["Cash", "Other"]],
    },
    {
        "field": "Delivery Status",
        "question_key": "ask_delivery_status",
        "kind": "choice",
        "state": ASK_DELIVERY_STATUS,
        "choices": [["Pending", "Delivered"], ["Pickup", "Cancelled"], ["Returned"]],
    },
    {"field": "Address/Note", "question_key": "ask_note", "kind": "text", "state": ASK_NOTE},
]
STATE_TO_STEP_INDEX = {step["state"]: index for index, step in enumerate(ORDER_WIZARD_STEPS)}
ORDER_ENTRY_STEP_COUNT = len(ORDER_WIZARD_STEPS) - 1
FIELD_EMOJIS = {
    "Customer Name": "👤",
    "Phone": "📞",
    "Item": "👗",
    "Size": "📏",
    "Color": "🎨",
    "Quantity": "🔢",
    "Amount": "💰",
    "Payment Status": "💳",
    "Payment Method": "🏦",
    "Delivery Status": "🚚",
    "Address/Note": "📝",
}


def compact_value(value: object, max_length: int = 12) -> str:
    text = str(value or "-").strip() or "-"
    if len(text) <= max_length:
        return text
    return text[: max_length - 1] + "…"



def settings_from_context(context: ContextTypes.DEFAULT_TYPE):
    return context.application.bot_data["settings"]



def storage_from_context(context: ContextTypes.DEFAULT_TYPE):
    return context.application.bot_data["storage"]



def order_service_from_context(context: ContextTypes.DEFAULT_TYPE):
    return context.application.bot_data["order_service"]



def admin_service_from_context(context: ContextTypes.DEFAULT_TYPE):
    return context.application.bot_data["admin_service"]



def message_from_update(update: Update) -> Message | None:
    if update.message:
        return update.message
    if update.callback_query:
        return update.callback_query.message
    return None



def bot_from_context(context: ContextTypes.DEFAULT_TYPE):
    if hasattr(context, "bot"):
        return context.bot
    return context.application.bot


async def reply_text_safe(update: Update, text: str, **kwargs) -> Message | None:
    message = message_from_update(update)
    if not message:
        logger.warning("Skipping reply_text because no target message exists")
        return None
    try:
        return await message.reply_text(text, **kwargs)
    except TimedOut:
        logger.warning("Telegram reply timed out; retrying once", exc_info=True)
        return await message.reply_text(text, **kwargs)



def get_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str | None:
    if "lang" in context.user_data:
        return context.user_data["lang"]
    user = update.effective_user
    if not user:
        return None
    lang = storage_from_context(context).get_user_language(user.id)
    if lang:
        context.user_data["lang"] = lang
    return lang



def user_identity(update: Update) -> tuple[int, str | None, str | None]:
    user = update.effective_user
    return user.id, user.username, user.first_name



def is_admin_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user = update.effective_user
    if not user:
        return False
    return admin_service_from_context(context).is_admin_user(user.id)



def main_menu_for(update: Update, context: ContextTypes.DEFAULT_TYPE, lang: str) -> ReplyKeyboardMarkup:
    return main_menu(lang, is_admin=is_admin_user(update, context))



def is_blocked_order_button_text(text: str) -> bool:
    blocked_names = (
        "add_order",
        "unpaid_list",
        "pending_list",
        "today_report",
        "admin_panel",
        "admin_orders",
        "admin_statistics",
        "admin_products",
        "admin_customers",
        "admin_menu_back",
        "admin_view_pending",
        "admin_unpaid_orders",
        "admin_view_all_orders",
        "admin_export_orders",
        "admin_today_summary",
        "admin_this_month",
        "admin_top_products",
        "admin_view_all_products",
        "admin_add_product",
        "admin_stock_alerts",
        "admin_view_all_customers",
        "admin_top_customers",
        "settings",
        "language",
        "back",
    )
    return any(re.fullmatch(button_regex(name), text) for name in blocked_names)



def order_step_index(context: ContextTypes.DEFAULT_TYPE) -> int:
    return context.user_data.get("order_step", 0)



def set_order_step(context: ContextTypes.DEFAULT_TYPE, step_index: int) -> None:
    context.user_data["order_step"] = step_index



def clear_order_wizard_state(context: ContextTypes.DEFAULT_TYPE) -> None:
    for key in ("order", "order_step", "order_message_id", "order_chat_id", "order_mode", "edit_key"):
        context.user_data.pop(key, None)



def render_order_wizard_text(lang: str, step_index: int, order: dict[str, str]) -> str:
    step = ORDER_WIZARD_STEPS[step_index]
    field_name = step["field"]
    field_label = f"{FIELD_EMOJIS.get(field_name, '➡️')} {field_name}"
    current_value = order.get(field_name)
    if current_value:
        field_label = f"{field_label}: {current_value}"
    return "\n".join([
        f"🧾 {t(lang, 'order_wizard_title')} · {step_index + 1}/{ORDER_ENTRY_STEP_COUNT}",
        field_label,
        t(lang, step["question_key"]),
    ])



def render_order_preview_text(lang: str, order: dict[str, str]) -> str:
    return "\n".join([
        t(lang, "order_wizard_preview"),
        "",
        order_preview(order, lang),
        "",
        t(lang, "correct_question"),
    ])



def render_order_wizard_markup(lang: str, step_index: int, order: dict[str, str] | None = None) -> InlineKeyboardMarkup:
    step = ORDER_WIZARD_STEPS[step_index]
    order = order or {}
    current_value = order.get(step["field"])
    rows: list[list[InlineKeyboardButton]] = []
    if step["kind"] == "choice":
        for choice_row in step["choices"]:
            rows.append([
                InlineKeyboardButton(f"✓ {choice}" if choice == current_value else choice, callback_data=f"wizard:choice:{choice}")
                for choice in choice_row
            ])
    nav_row: list[InlineKeyboardButton] = []
    if step_index > 0:
        nav_row.append(InlineKeyboardButton(t(lang, "back"), callback_data="wizard:back"))
    nav_row.append(InlineKeyboardButton(t(lang, "cancel"), callback_data="wizard:cancel"))
    rows.append(nav_row)
    return InlineKeyboardMarkup(rows)



def render_order_preview_markup(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(t(lang, "confirm"), callback_data="wizard:confirm"),
            InlineKeyboardButton(t(lang, "change"), callback_data="wizard:change"),
            InlineKeyboardButton(t(lang, "cancel"), callback_data="wizard:cancel"),
        ]]
    )


def render_edit_field_picker_text(lang: str) -> str:
    if lang == "my":
        return "ဘာကို ပြင်ချင်ပါသလဲ?\n\nButton ကိုနှိပ်ပါ။ ဒါမှမဟုတ် Qty, Amt, Ph လို short key ရိုက်လည်းရပါတယ်။"
    return "What do you want to change?\n\nTap a button, or type a short key like Qty, Amt, or Ph."


def render_edit_field_picker_markup(order: dict[str, str] | None = None) -> InlineKeyboardMarkup:
    order = order or {}
    keys = list(EDIT_FIELDS)
    rows: list[list[InlineKeyboardButton]] = []
    for index in range(0, len(keys), 2):
        row: list[InlineKeyboardButton] = []
        for key in keys[index:index + 2]:
            field = EDIT_FIELDS[key]
            row.append(InlineKeyboardButton(f"{key}: {compact_value(order.get(field))}", callback_data=f"wizard:edit:{key}"))
        rows.append(row)
    rows.append([InlineKeyboardButton("❌ Cancel", callback_data="wizard:cancel")])
    return InlineKeyboardMarkup(rows)


def render_edit_value_text(lang: str, key: str) -> str:
    return t(lang, "enter_new_value", field=EDIT_FIELDS[key])


async def edit_order_wizard_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    bot = bot_from_context(context)
    lang = get_lang(update, context) or "en"
    step_index = order_step_index(context)
    order = context.user_data["order"]
    if step_index >= len(ORDER_WIZARD_STEPS):
        text = render_order_preview_text(lang, order)
        markup = render_order_preview_markup(lang)
    else:
        text = render_order_wizard_text(lang, step_index, order)
        markup = render_order_wizard_markup(lang, step_index, order)
    await bot.edit_message_text(
        chat_id=context.user_data["order_chat_id"],
        message_id=context.user_data["order_message_id"],
        text=text,
        reply_markup=markup,
    )


async def delete_user_answer_if_possible(update: Update) -> None:
    message = update.message
    if not message:
        return
    try:
        await message.delete()
    except Exception:
        logger.info("Could not delete user wizard answer", exc_info=True)


async def guard_order_step_input(update: Update, context: ContextTypes.DEFAULT_TYPE, current_state: int) -> int | None:
    message = update.message
    if not message or not message.text:
        return None
    text = message.text.strip()
    if not is_blocked_order_button_text(text):
        return None
    lang = get_lang(update, context) or "en"
    await reply_text_safe(update, t(lang, "order_in_progress_blocked"))
    return current_state


async def reject_manual_choice_input(update: Update, context: ContextTypes.DEFAULT_TYPE, current_state: int) -> int:
    blocked_state = await guard_order_step_input(update, context, current_state)
    if blocked_state is not None:
        return blocked_state
    lang = get_lang(update, context) or "en"
    await reply_text_safe(update, t(lang, "order_use_buttons"))
    return current_state


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context)
    if not lang:
        await reply_text_safe(update, t("en", "choose_language"), reply_markup=language_menu())
        return
    await reply_text_safe(update, t(lang, "welcome"), reply_markup=main_menu_for(update, context, lang))


async def choose_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text.strip()
    lang = "my" if text == "မြန်မာ" else "en"
    user_id, username, first_name = user_identity(update)
    storage_from_context(context).set_user_language(user_id, username, first_name, lang)
    context.user_data["lang"] = lang
    await reply_text_safe(update, t(lang, "language_saved"), reply_markup=main_menu_for(update, context, lang))


async def show_settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    await reply_text_safe(update, t(lang, "settings_title"), reply_markup=settings_menu(lang))


async def ask_language_change(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await reply_text_safe(update, t(get_lang(update, context) or "en", "choose_language"), reply_markup=language_menu())


async def back_to_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    await reply_text_safe(update, t(lang, "welcome"), reply_markup=main_menu_for(update, context, lang))


async def show_admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if not is_admin_user(update, context):
        await reply_text_safe(update, t(lang, "admin_access_denied"), reply_markup=main_menu_for(update, context, lang))
        return
    await reply_text_safe(update, t(lang, "admin_panel_title"), reply_markup=admin_menu(lang))


async def reject_non_admin(update: Update, context: ContextTypes.DEFAULT_TYPE, lang: str) -> bool:
    if is_admin_user(update, context):
        return False
    await reply_text_safe(update, t(lang, "admin_access_denied"), reply_markup=main_menu_for(update, context, lang))
    return True


async def show_admin_orders_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    await reply_text_safe(update, t(lang, "admin_orders_title"), reply_markup=admin_orders_menu(lang))


async def show_admin_statistics_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    await reply_text_safe(update, t(lang, "admin_statistics_title"), reply_markup=admin_statistics_menu(lang))


async def show_admin_products_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    await reply_text_safe(update, t(lang, "admin_products_title"), reply_markup=admin_products_menu(lang))


async def show_admin_customers_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    await reply_text_safe(update, t(lang, "admin_customers_title"), reply_markup=admin_customers_menu(lang))


async def show_all_orders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    rows = admin_service_from_context(context).all_orders()
    title = "All Orders 📋" if lang == "en" else "အော်ဒါအားလုံး 📋"
    empty = "No orders found ✅" if lang == "en" else "အော်ဒါမရှိပါ။ ✅"
    await reply_text_safe(update, list_message(title, rows, empty), reply_markup=admin_orders_menu(lang))


async def show_admin_statistics_coming_soon(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    await reply_text_safe(update, t(lang, "admin_coming_soon"), reply_markup=admin_statistics_menu(lang))


async def show_admin_products_coming_soon(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    await reply_text_safe(update, t(lang, "admin_coming_soon"), reply_markup=admin_products_menu(lang))


async def show_admin_customers_coming_soon(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    await reply_text_safe(update, t(lang, "admin_coming_soon"), reply_markup=admin_customers_menu(lang))


async def begin_order(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_lang(update, context)
    if not lang:
        await reply_text_safe(update, t("en", "choose_language"), reply_markup=language_menu())
        return ConversationHandler.END
    context.user_data["order"] = {}
    context.user_data["order_mode"] = "wizard"
    set_order_step(context, 0)
    sent = await reply_text_safe(
        update,
        render_order_wizard_text(lang, 0, {}),
        reply_markup=render_order_wizard_markup(lang, 0),
    )
    if sent:
        context.user_data["order_message_id"] = sent.message_id
        context.user_data["order_chat_id"] = sent.chat_id
    return ASK_NAME


async def handle_text_step(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    current_state: int,
    field_name: str,
    next_state: int,
    numeric_error_key: str | None = None,
) -> int:
    blocked_state = await guard_order_step_input(update, context, current_state)
    if blocked_state is not None:
        return blocked_state
    lang = get_lang(update, context) or "en"
    raw = update.message.text.strip()
    value = raw
    if numeric_error_key:
        cleaned = raw.replace(",", "")
        if not cleaned.isdigit():
            await reply_text_safe(update, t(lang, numeric_error_key))
            return current_state
        value = cleaned
    context.user_data["order"][field_name] = value
    await delete_user_answer_if_possible(update)
    set_order_step(context, STATE_TO_STEP_INDEX[next_state])
    await edit_order_wizard_message(update, context)
    return next_state


async def ask_phone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await handle_text_step(update, context, current_state=ASK_NAME, field_name="Customer Name", next_state=ASK_PHONE)


async def ask_item(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await handle_text_step(update, context, current_state=ASK_PHONE, field_name="Phone", next_state=ASK_ITEM)


async def ask_size(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await handle_text_step(update, context, current_state=ASK_ITEM, field_name="Item", next_state=ASK_SIZE)


async def ask_color(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await handle_text_step(update, context, current_state=ASK_SIZE, field_name="Size", next_state=ASK_COLOR)


async def ask_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await handle_text_step(update, context, current_state=ASK_COLOR, field_name="Color", next_state=ASK_QUANTITY)


async def ask_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await handle_text_step(
        update,
        context,
        current_state=ASK_QUANTITY,
        field_name="Quantity",
        next_state=ASK_AMOUNT,
        numeric_error_key="invalid_quantity",
    )


async def ask_payment_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await handle_text_step(
        update,
        context,
        current_state=ASK_AMOUNT,
        field_name="Amount",
        next_state=ASK_PAYMENT_STATUS,
        numeric_error_key="invalid_amount",
    )


async def ask_payment_method(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await reject_manual_choice_input(update, context, ASK_PAYMENT_STATUS)


async def ask_delivery_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await reject_manual_choice_input(update, context, ASK_PAYMENT_METHOD)


async def ask_note(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await reject_manual_choice_input(update, context, ASK_DELIVERY_STATUS)


async def show_preview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    blocked_state = await guard_order_step_input(update, context, ASK_NOTE)
    if blocked_state is not None:
        return blocked_state
    lang = get_lang(update, context) or "en"
    context.user_data["order"]["Address/Note"] = update.message.text.strip() or "-"
    await delete_user_answer_if_possible(update)
    return await send_order_preview(update, context, lang)


async def send_order_preview(update: Update, context: ContextTypes.DEFAULT_TYPE, lang: str) -> int:
    set_order_step(context, len(ORDER_WIZARD_STEPS))
    sent = await reply_text_safe(
        update,
        render_order_preview_text(lang, context.user_data["order"]),
        reply_markup=render_order_preview_markup(lang),
    )
    if sent:
        context.user_data["order_message_id"] = sent.message_id
        context.user_data["order_chat_id"] = sent.chat_id
    return ASK_CONFIRM


async def finish_order(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_lang(update, context) or "en"
    order = dict(context.user_data["order"])
    order["Status"] = "Open"
    row = order_service_from_context(context).create_order(order)
    clear_order_wizard_state(context)
    await reply_text_safe(update, saved_message(row, lang), reply_markup=main_menu_for(update, context, lang))
    return ConversationHandler.END


async def confirm_or_change(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_lang(update, context) or "en"
    text = update.message.text.strip()
    if text in {"✅ Confirm", "✅ အတည်ပြု"}:
        return await finish_order(update, context)
    if text in {"✏️ Change", "✏️ ပြင်မယ်"}:
        await reply_text_safe(update, render_edit_field_picker_text(lang), reply_markup=render_edit_field_picker_markup(context.user_data["order"]))
        return ASK_EDIT_KEY
    if text in {"❌ Cancel", "❌ မလုပ်တော့ပါ", "Cancel / မလုပ်တော့ပါ"}:
        return await cancel(update, context)
    await reply_text_safe(update, t(lang, "order_use_buttons"))
    return ASK_CONFIRM


async def handle_wizard_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    lang = get_lang(update, context) or "en"
    step_index = order_step_index(context)

    if data == "wizard:cancel":
        return await cancel(update, context)

    if data == "wizard:back":
        set_order_step(context, max(0, step_index - 1))
        await edit_order_wizard_message(update, context)
        return ORDER_WIZARD_STEPS[order_step_index(context)]["state"]

    if data == "wizard:confirm":
        return await finish_order(update, context)

    if data == "wizard:change":
        await bot_from_context(context).edit_message_text(
            chat_id=context.user_data["order_chat_id"],
            message_id=context.user_data["order_message_id"],
            text=render_edit_field_picker_text(lang),
            reply_markup=render_edit_field_picker_markup(context.user_data["order"]),
        )
        return ASK_EDIT_KEY

    if data.startswith("wizard:edit:"):
        key = data.split(":", 2)[2]
        if key not in EDIT_FIELDS:
            await reply_text_safe(update, t(lang, "invalid_key"))
            return ASK_EDIT_KEY
        context.user_data["edit_key"] = key
        await bot_from_context(context).edit_message_text(
            chat_id=context.user_data["order_chat_id"],
            message_id=context.user_data["order_message_id"],
            text=render_edit_value_text(lang, key),
        )
        return ASK_EDIT_VALUE

    if data.startswith("wizard:choice:"):
        if step_index >= len(ORDER_WIZARD_STEPS):
            await reply_text_safe(update, t(lang, "order_use_buttons"))
            return ASK_CONFIRM
        value = data.split(":", 2)[2]
        field_name = ORDER_WIZARD_STEPS[step_index]["field"]
        context.user_data["order"][field_name] = value
        next_step = step_index + 1
        set_order_step(context, next_step)
        if next_step == STATE_TO_STEP_INDEX[ASK_NOTE]:
            context.user_data["order"].setdefault("Address/Note", "-")
            return await send_order_preview(update, context, lang)
        await edit_order_wizard_message(update, context)
        if next_step >= len(ORDER_WIZARD_STEPS):
            return ASK_CONFIRM
        return ORDER_WIZARD_STEPS[next_step]["state"]

    await reply_text_safe(update, t(lang, "order_use_buttons"))
    return ORDER_WIZARD_STEPS[min(step_index, len(ORDER_WIZARD_STEPS) - 1)]["state"]


async def receive_edit_key(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_lang(update, context) or "en"
    key = normalize_edit_key(update.message.text)
    if not key:
        await reply_text_safe(update, t(lang, "invalid_key"))
        return ASK_EDIT_KEY
    context.user_data["edit_key"] = key
    await reply_text_safe(update, render_edit_value_text(lang, key))
    return ASK_EDIT_VALUE


async def receive_edit_value(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_lang(update, context) or "en"
    key = context.user_data.get("edit_key")
    field = EDIT_FIELDS[key]
    value = update.message.text.strip()
    cleaned = value.replace(",", "")
    if key == "Qty" and not cleaned.isdigit():
        await reply_text_safe(update, t(lang, "invalid_quantity"))
        return ASK_EDIT_VALUE
    if key == "Amt" and not cleaned.isdigit():
        await reply_text_safe(update, t(lang, "invalid_amount"))
        return ASK_EDIT_VALUE
    context.user_data["order"][field] = cleaned if key in {"Qty", "Amt"} else value
    context.user_data.pop("edit_key", None)
    set_order_step(context, len(ORDER_WIZARD_STEPS))
    await edit_order_wizard_message(update, context)
    return ASK_CONFIRM


async def show_unpaid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    rows = admin_service_from_context(context).unpaid_orders()
    title = "Unpaid List 📋" if lang == "en" else "မရှင်းရစာရင်း 📋"
    empty = "No unpaid/COD/deposit orders ✅" if lang == "en" else "မရှင်းရ/COD/Deposit order မရှိပါ ✅"
    await reply_text_safe(update, list_message(title, rows, empty), reply_markup=admin_orders_menu(lang))


async def show_pending(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    rows = admin_service_from_context(context).pending_delivery_orders()
    title = "Pending Delivery 🚚" if lang == "en" else "ပို့ရန်စာရင်း 🚚"
    empty = "No pending delivery orders ✅" if lang == "en" else "ပို့ရန်ကျန် order မရှိပါ ✅"
    await reply_text_safe(update, list_message(title, rows, empty), reply_markup=admin_orders_menu(lang))


async def show_report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = get_lang(update, context) or "en"
    if await reject_non_admin(update, context, lang):
        return
    report = admin_service_from_context(context).today_report()
    await reply_text_safe(update, today_report_message(report, lang), reply_markup=admin_statistics_menu(lang))


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    lang = get_lang(update, context) or "en"
    clear_order_wizard_state(context)
    await reply_text_safe(update, t(lang, "cancelled"), reply_markup=main_menu_for(update, context, lang))
    return ConversationHandler.END



def main() -> None:
    settings = load_settings()
    storage = build_storage(settings)
    storage.setup()

    app = Application.builder().token(settings.telegram_bot_token).build()
    app.bot_data["settings"] = settings
    app.bot_data["storage"] = storage
    app.bot_data["order_service"] = OrderService(storage)
    app.bot_data["admin_service"] = AdminService(storage)

    wizard_callbacks = [CallbackQueryHandler(handle_wizard_callback, pattern=r"^wizard:")]
    conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(button_regex("add_order")), begin_order)],
        states={
            ASK_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_phone), *wizard_callbacks],
            ASK_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_item), *wizard_callbacks],
            ASK_ITEM: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_size), *wizard_callbacks],
            ASK_SIZE: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_color), *wizard_callbacks],
            ASK_COLOR: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_quantity), *wizard_callbacks],
            ASK_QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_amount), *wizard_callbacks],
            ASK_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_payment_status), *wizard_callbacks],
            ASK_PAYMENT_STATUS: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_payment_method), *wizard_callbacks],
            ASK_PAYMENT_METHOD: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_delivery_status), *wizard_callbacks],
            ASK_DELIVERY_STATUS: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_note), *wizard_callbacks],
            ASK_NOTE: [MessageHandler(filters.TEXT & ~filters.COMMAND, show_preview), *wizard_callbacks],
            ASK_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_or_change), *wizard_callbacks],
            ASK_EDIT_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_edit_key), *wizard_callbacks],
            ASK_EDIT_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_edit_value)],
        },
        fallbacks=[CommandHandler("cancel", cancel), MessageHandler(filters.Regex(button_regex("cancel")), cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Regex("^(English|မြန်မာ)$"), choose_language))
    app.add_handler(conv)
    app.add_handler(MessageHandler(filters.Regex(button_regex("settings")), show_settings))
    app.add_handler(MessageHandler(filters.Regex(button_regex("language")), ask_language_change))
    app.add_handler(MessageHandler(filters.Regex(button_regex("back")), back_to_menu))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_menu_back")), show_admin_panel))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_orders")), show_admin_orders_menu))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_statistics")), show_admin_statistics_menu))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_products")), show_admin_products_menu))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_customers")), show_admin_customers_menu))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_view_pending")), show_pending))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_unpaid_orders")), show_unpaid))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_view_all_orders")), show_all_orders))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_export_orders")), show_admin_orders_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_today_summary")), show_report))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_this_month")), show_admin_statistics_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_top_products")), show_admin_statistics_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_view_all_products")), show_admin_products_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_add_product")), show_admin_products_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_stock_alerts")), show_admin_products_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_view_all_customers")), show_admin_customers_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_top_customers")), show_admin_customers_coming_soon))
    app.add_handler(MessageHandler(filters.Regex(button_regex("unpaid_list")), show_unpaid))
    app.add_handler(MessageHandler(filters.Regex(button_regex("pending_list")), show_pending))
    app.add_handler(MessageHandler(filters.Regex(button_regex("today_report")), show_report))
    app.add_handler(MessageHandler(filters.Regex(button_regex("admin_panel")), show_admin_panel))

    logger.info("Bot started. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
