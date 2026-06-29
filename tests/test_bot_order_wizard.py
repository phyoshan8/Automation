from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.bot import (
    ASK_CONFIRM,
    ASK_EDIT_KEY,
    ASK_EDIT_VALUE,
    ASK_NAME,
    ASK_PHONE,
    begin_order,
    handle_wizard_callback,
    ask_phone,
    receive_edit_value,
    render_edit_field_picker_markup,
    render_order_wizard_text,
    render_order_wizard_markup,
)
from src.i18n import t


class FakeStorage:
    def get_user_language(self, telegram_user_id):
        return "en"


class FakeOrderService:
    def create_order(self, order):
        saved = dict(order)
        saved["id"] = 99
        return saved


class FakeAdminService:
    def is_admin_user(self, telegram_user_id):
        return True


class FakeBot:
    def __init__(self):
        self.edit_message_text = AsyncMock()


class FakeSentMessage(SimpleNamespace):
    pass


class FakeCallbackQuery:
    def __init__(self, data: str):
        self.data = data
        self.answer = AsyncMock()
        self.message = SimpleNamespace(reply_text=AsyncMock(), chat_id=777, message_id=55)


def make_context():
    bot = FakeBot()
    return SimpleNamespace(
        user_data={},
        application=SimpleNamespace(
            bot=bot,
            bot_data={
                "storage": FakeStorage(),
                "order_service": FakeOrderService(),
                "admin_service": FakeAdminService(),
            },
        ),
        bot=bot,
    )


def make_update(*, text: str = "", sent_message: FakeSentMessage | None = None):
    if sent_message is None:
        sent_message = FakeSentMessage(message_id=55, chat_id=777)
    reply_text = AsyncMock(return_value=sent_message)
    delete = AsyncMock()
    message = SimpleNamespace(text=text, reply_text=reply_text, delete=delete, chat_id=777, message_id=11)
    return SimpleNamespace(
        effective_user=SimpleNamespace(id=123, username="aye", first_name="Aye"),
        message=message,
        callback_query=None,
    )


def test_begin_order_creates_single_wizard_message():
    context = make_context()
    update = make_update()

    state = asyncio.run(begin_order(update, context))

    assert state == ASK_NAME
    assert context.user_data["order"] == {}
    assert context.user_data["order_step"] == 0
    assert context.user_data["order_message_id"] == 55
    assert context.user_data["order_chat_id"] == 777
    update.message.reply_text.assert_awaited_once()
    args, kwargs = update.message.reply_text.await_args
    assert "🧾" in args[0]
    assert t("en", "order_wizard_title") in args[0]
    assert t("en", "ask_name") in args[0]
    assert kwargs["reply_markup"].inline_keyboard[0][0].text == t("en", "cancel")


def test_wizard_text_does_not_show_full_current_answers_block():
    text = render_order_wizard_text(
        "en",
        6,
        {
            "Customer Name": "Aye",
            "Phone": "09999",
            "Item": "Dress",
            "Size": "M",
            "Color": "Black",
            "Quantity": "1",
        },
    )

    assert "Current answers:" not in text
    assert "Customer Name: Aye" not in text
    assert "Phone: 09999" not in text
    assert "🧾 Add Order · 7/" in text
    assert "💰 Amount" in text


def test_text_answer_edits_existing_wizard_message_instead_of_sending_new_prompt():
    context = make_context()
    context.user_data.update(
        {
            "lang": "en",
            "order": {},
            "order_step": 0,
            "order_message_id": 55,
            "order_chat_id": 777,
            "order_mode": "wizard",
        }
    )
    update = make_update(text="Shann")

    state = asyncio.run(ask_phone(update, context))

    assert state == ASK_PHONE
    assert context.user_data["order"] == {"Customer Name": "Shann"}
    assert context.user_data["order_step"] == 1
    update.message.delete.assert_awaited_once()
    update.message.reply_text.assert_not_awaited()
    context.bot.edit_message_text.assert_awaited_once()
    kwargs = context.bot.edit_message_text.await_args.kwargs
    assert kwargs["chat_id"] == 777
    assert kwargs["message_id"] == 55
    assert t("en", "ask_phone") in kwargs["text"]
    assert "Current answers:" not in kwargs["text"]
    assert "Customer Name: Shann" not in kwargs["text"]


def test_choice_step_uses_inline_buttons_not_reply_keyboard():
    markup = render_order_wizard_markup("en", 7)

    assert hasattr(markup, "inline_keyboard")
    first_row = [button.text for button in markup.inline_keyboard[0]]
    assert first_row == ["Paid", "Unpaid"]


def test_choice_markup_marks_existing_selected_value():
    markup = render_order_wizard_markup("en", 7, {"Payment Status": "COD"})

    button_texts = [button.text for row in markup.inline_keyboard for button in row]
    assert "✓ COD" in button_texts
    assert "COD" not in button_texts


def test_back_button_edits_same_wizard_message_to_previous_step():
    context = make_context()
    context.user_data.update(
        {
            "lang": "en",
            "order": {"Customer Name": "Shann", "Phone": "09999"},
            "order_step": 2,
            "order_message_id": 55,
            "order_chat_id": 777,
            "order_mode": "wizard",
        }
    )
    query = FakeCallbackQuery("wizard:back")
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123, username="aye", first_name="Aye"),
        message=None,
        callback_query=query,
    )

    state = asyncio.run(handle_wizard_callback(update, context))

    assert state == ASK_PHONE
    assert context.user_data["order_step"] == 1
    query.answer.assert_awaited_once()
    kwargs = context.bot.edit_message_text.await_args.kwargs
    assert t("en", "ask_phone") in kwargs["text"]


def test_confirm_button_saves_order_from_preview_and_clears_wizard_state():
    context = make_context()
    context.user_data.update(
        {
            "lang": "en",
            "order": {
                "Customer Name": "Shann",
                "Phone": "09999",
                "Item": "Dress",
                "Size": "M",
                "Color": "Black",
                "Quantity": "1",
                "Amount": "45000",
                "Payment Status": "Paid",
                "Payment Method": "KPay",
                "Delivery Status": "Pending",
                "Address/Note": "YGN",
            },
            "order_step": 11,
            "order_message_id": 55,
            "order_chat_id": 777,
            "order_mode": "wizard",
        }
    )
    query = FakeCallbackQuery("wizard:confirm")
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123, username="aye", first_name="Aye"),
        message=None,
        callback_query=query,
    )

    asyncio.run(handle_wizard_callback(update, context))

    assert "order" not in context.user_data
    assert "order_step" not in context.user_data
    assert "order_message_id" not in context.user_data
    query.message.reply_text.assert_awaited_once()


def test_delivery_choice_goes_to_preview_with_blank_note_by_default():
    context = make_context()
    context.user_data.update(
        {
            "lang": "en",
            "order": {
                "Customer Name": "Shann",
                "Phone": "09999",
                "Item": "Dress",
                "Size": "M",
                "Color": "Black",
                "Quantity": "1",
                "Amount": "45000",
                "Payment Status": "Paid",
                "Payment Method": "KPay",
            },
            "order_step": 9,
            "order_message_id": 55,
            "order_chat_id": 777,
            "order_mode": "wizard",
        }
    )
    query = FakeCallbackQuery("wizard:choice:Pending")
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123, username="aye", first_name="Aye"),
        message=None,
        callback_query=query,
    )

    state = asyncio.run(handle_wizard_callback(update, context))

    assert state == ASK_CONFIRM
    assert context.user_data["order"]["Delivery Status"] == "Pending"
    assert context.user_data["order"]["Address/Note"] == "-"
    query.message.reply_text.assert_awaited_once()
    args, kwargs = query.message.reply_text.await_args
    assert "Order Preview" in args[0]
    assert kwargs["reply_markup"].inline_keyboard[0][0].text == t("en", "confirm")


def test_change_picker_buttons_include_current_values_compactly():
    markup = render_edit_field_picker_markup(
        {
            "Customer Name": "Aye Aye",
            "Phone": "09999888877",
            "Quantity": "2",
            "Amount": "45000",
            "Address/Note": "Very long delivery note here",
        }
    )

    button_texts = [button.text for row in markup.inline_keyboard for button in row]
    assert "Cus: Aye Aye" in button_texts
    assert "Qty: 2" in button_texts
    assert "Amt: 45000" in button_texts
    assert any(text.startswith("Note: Very long") and text.endswith("…") for text in button_texts)


def test_preview_change_button_shows_friendly_field_picker():
    context = make_context()
    context.user_data.update(
        {
            "lang": "en",
            "order": {"Quantity": "1", "Amount": "45000"},
            "order_step": 11,
            "order_message_id": 55,
            "order_chat_id": 777,
            "order_mode": "wizard",
        }
    )
    query = FakeCallbackQuery("wizard:change")
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123, username="aye", first_name="Aye"),
        message=None,
        callback_query=query,
    )

    state = asyncio.run(handle_wizard_callback(update, context))

    assert state == ASK_EDIT_KEY
    kwargs = context.bot.edit_message_text.await_args.kwargs
    assert "What do you want to change?" in kwargs["text"]
    button_texts = [button.text for row in kwargs["reply_markup"].inline_keyboard for button in row]
    assert "Qty: 1" in button_texts
    assert "Amt: 45000" in button_texts


def test_field_picker_button_asks_for_new_value():
    context = make_context()
    context.user_data.update(
        {
            "lang": "en",
            "order": {"Quantity": "1", "Amount": "45000"},
            "order_step": 11,
            "order_message_id": 55,
            "order_chat_id": 777,
            "order_mode": "wizard",
        }
    )
    query = FakeCallbackQuery("wizard:edit:Qty")
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123, username="aye", first_name="Aye"),
        message=None,
        callback_query=query,
    )

    state = asyncio.run(handle_wizard_callback(update, context))

    assert state == ASK_EDIT_VALUE
    assert context.user_data["edit_key"] == "Qty"
    kwargs = context.bot.edit_message_text.await_args.kwargs
    assert "Enter new value for Quantity." in kwargs["text"]


def test_change_quantity_then_returns_to_preview_with_updated_value():
    context = make_context()
    context.user_data.update(
        {
            "lang": "en",
            "order": {
                "Customer Name": "Shann",
                "Phone": "09999",
                "Item": "Dress",
                "Size": "M",
                "Color": "Black",
                "Quantity": "1",
                "Amount": "45000",
                "Payment Status": "Paid",
                "Payment Method": "KPay",
                "Delivery Status": "Pending",
                "Address/Note": "-",
            },
            "order_step": 11,
            "order_message_id": 55,
            "order_chat_id": 777,
            "order_mode": "wizard",
            "edit_key": "Qty",
        }
    )
    update = make_update(text="3")

    state = asyncio.run(receive_edit_value(update, context))

    assert state == ASK_CONFIRM
    assert context.user_data["order"]["Quantity"] == "3"
    kwargs = context.bot.edit_message_text.await_args.kwargs
    assert "Qty: 3" in kwargs["text"]
    assert kwargs["reply_markup"].inline_keyboard[0][0].text == t("en", "confirm")
