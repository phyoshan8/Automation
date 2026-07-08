from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.bot import (
    ASK_PHONE,
    ask_item,
    main_menu_for,
    show_admin_customers_coming_soon,
    show_admin_customers_menu,
    show_admin_orders_coming_soon,
    show_admin_orders_menu,
    show_admin_panel,
    show_admin_products_coming_soon,
    show_admin_products_menu,
    show_admin_statistics_coming_soon,
    show_admin_statistics_menu,
    show_pending,
    show_report,
    show_unpaid,
)
from src.i18n import t


def keyboard_text(markup):
    return [[button.text for button in row] for row in markup.keyboard]


class FakeStorage:
    def get_user_language(self, telegram_user_id):
        return "en"


class FakeAdminService:
    def __init__(self, is_admin: bool):
        self.is_admin = is_admin

    def is_admin_user(self, telegram_user_id):
        return self.is_admin

    def unpaid_orders(self):
        return []

    def pending_delivery_orders(self):
        return []

    def today_report(self):
        return {"total_orders": 0, "total_amount": 0, "unpaid_amount": 0, "unpaid_count": 0, "pending_count": 0}


def make_context(*, is_admin: bool):
    return SimpleNamespace(
        user_data={},
        application=SimpleNamespace(
            bot_data={
                "storage": FakeStorage(),
                "admin_service": FakeAdminService(is_admin=is_admin),
            }
        ),
    )


def make_update():
    return SimpleNamespace(
        effective_user=SimpleNamespace(id=123, username="aye", first_name="Aye"),
        message=SimpleNamespace(text="", reply_text=AsyncMock()),
    )


def test_main_menu_for_adds_admin_button_for_admin_user():
    update = make_update()
    context = make_context(is_admin=True)

    markup = main_menu_for(update, context, "en")

    assert [t("en", "admin_panel")] in keyboard_text(markup)


def test_main_menu_for_hides_admin_button_for_non_admin_user():
    update = make_update()
    context = make_context(is_admin=False)

    markup = main_menu_for(update, context, "en")

    assert [t("en", "admin_panel")] not in keyboard_text(markup)


def test_show_admin_panel_blocks_non_admin_user():
    update = make_update()
    context = make_context(is_admin=False)

    asyncio.run(show_admin_panel(update, context))

    update.message.reply_text.assert_awaited_once()
    args, kwargs = update.message.reply_text.await_args
    assert args[0] == t("en", "admin_access_denied")
    assert [t("en", "admin_panel")] not in keyboard_text(kwargs["reply_markup"])


def test_show_admin_panel_allows_admin_user():
    update = make_update()
    context = make_context(is_admin=True)

    asyncio.run(show_admin_panel(update, context))

    update.message.reply_text.assert_awaited_once()
    args, kwargs = update.message.reply_text.await_args
    assert args[0] == t("en", "admin_panel_title")
    assert [t("en", "admin_orders"), t("en", "admin_statistics")] in keyboard_text(kwargs["reply_markup"])
    assert [t("en", "admin_products"), t("en", "admin_customers")] in keyboard_text(kwargs["reply_markup"])
    assert [t("en", "back")] in keyboard_text(kwargs["reply_markup"])


def test_admin_submenu_handlers_block_non_admin_users():
    for handler in [show_admin_orders_menu, show_admin_statistics_menu, show_admin_products_menu, show_admin_customers_menu]:
        update = make_update()
        context = make_context(is_admin=False)

        asyncio.run(handler(update, context))

        update.message.reply_text.assert_awaited_once()
        args, kwargs = update.message.reply_text.await_args
        assert args[0] == t("en", "admin_access_denied")
        assert [t("en", "admin_panel")] not in keyboard_text(kwargs["reply_markup"])


def test_admin_category_handlers_show_submenus_for_admin_users():
    cases = [
        (show_admin_orders_menu, "admin_orders_title", "admin_view_pending"),
        (show_admin_statistics_menu, "admin_statistics_title", "admin_today_summary"),
        (show_admin_products_menu, "admin_products_title", "admin_add_product"),
        (show_admin_customers_menu, "admin_customers_title", "admin_top_customers"),
    ]

    for handler, title_key, expected_button_key in cases:
        update = make_update()
        context = make_context(is_admin=True)

        asyncio.run(handler(update, context))

        update.message.reply_text.assert_awaited_once()
        args, kwargs = update.message.reply_text.await_args
        assert args[0] == t("en", title_key)
        assert any(t("en", expected_button_key) in row for row in keyboard_text(kwargs["reply_markup"]))
        assert [t("en", "admin_menu_back")] in keyboard_text(kwargs["reply_markup"])
        assert [t("en", "back")] not in keyboard_text(kwargs["reply_markup"])


def test_admin_report_handlers_block_non_admin_users():
    for handler in [show_unpaid, show_pending, show_report]:
        update = make_update()
        context = make_context(is_admin=False)

        asyncio.run(handler(update, context))

        update.message.reply_text.assert_awaited_once()
        args, kwargs = update.message.reply_text.await_args
        assert args[0] == t("en", "admin_access_denied")
        assert [t("en", "admin_panel")] not in keyboard_text(kwargs["reply_markup"])


def test_pending_and_unpaid_actions_return_orders_submenu_for_admin_user():
    for handler in [show_pending, show_unpaid]:
        update = make_update()
        context = make_context(is_admin=True)

        asyncio.run(handler(update, context))

        args, kwargs = update.message.reply_text.await_args
        assert args[0]
        assert [t("en", "admin_view_pending"), t("en", "admin_unpaid_orders")] in keyboard_text(kwargs["reply_markup"])


def test_today_summary_returns_statistics_submenu_for_admin_user():
    update = make_update()
    context = make_context(is_admin=True)

    asyncio.run(show_report(update, context))

    args, kwargs = update.message.reply_text.await_args
    assert args[0]
    assert [t("en", "admin_today_summary"), t("en", "admin_this_month")] in keyboard_text(kwargs["reply_markup"])


def test_unimplemented_admin_actions_show_coming_soon_and_stay_in_submenu():
    cases = [
        (show_admin_orders_coming_soon, "admin_view_pending"),
        (show_admin_statistics_coming_soon, "admin_today_summary"),
        (show_admin_products_coming_soon, "admin_add_product"),
        (show_admin_customers_coming_soon, "admin_top_customers"),
    ]

    for handler, expected_button_key in cases:
        update = make_update()
        context = make_context(is_admin=True)

        asyncio.run(handler(update, context))

        args, kwargs = update.message.reply_text.await_args
        assert args[0] == t("en", "admin_coming_soon")
        assert any(t("en", expected_button_key) in row for row in keyboard_text(kwargs["reply_markup"]))


def test_order_step_blocks_admin_panel_text_during_active_order():
    update = make_update()
    update.message.text = "🛠️ Admin Panel"
    context = make_context(is_admin=True)
    context.user_data["order"] = {"Customer Name": "Shann"}

    state = asyncio.run(ask_item(update, context))

    assert state == ASK_PHONE
    assert context.user_data["order"] == {"Customer Name": "Shann"}
    update.message.reply_text.assert_awaited_once()
    args, _ = update.message.reply_text.await_args
    assert args[0] == t("en", "order_in_progress_blocked")


def test_order_step_blocks_new_admin_menu_text_during_active_order():
    update = make_update()
    update.message.text = t("en", "admin_orders")
    context = make_context(is_admin=True)
    context.user_data["order"] = {"Customer Name": "Shann"}

    state = asyncio.run(ask_item(update, context))

    assert state == ASK_PHONE
    assert context.user_data["order"] == {"Customer Name": "Shann"}
    update.message.reply_text.assert_awaited_once()
    args, _ = update.message.reply_text.await_args
    assert args[0] == t("en", "order_in_progress_blocked")
