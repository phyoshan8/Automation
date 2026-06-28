from src.i18n import (
    admin_customers_menu,
    admin_menu,
    admin_orders_menu,
    admin_products_menu,
    admin_statistics_menu,
    main_menu,
    t,
)


def test_admin_menu_contains_report_and_admin_actions():
    markup = main_menu("en", is_admin=True)
    keyboard = [[button.text for button in row] for row in markup.keyboard]

    assert [t("en", "admin_panel")] in keyboard
    assert [t("en", "unpaid_list"), t("en", "pending_list")] not in keyboard


def test_admin_panel_menu_contains_category_buttons_and_back():
    markup = admin_menu("en")
    keyboard = [[button.text for button in row] for row in markup.keyboard]

    assert [t("en", "admin_orders"), t("en", "admin_statistics")] in keyboard
    assert [t("en", "admin_products"), t("en", "admin_customers")] in keyboard
    assert [t("en", "back")] in keyboard
    assert [t("en", "unpaid_list"), t("en", "pending_list")] not in keyboard
    assert [t("en", "today_report")] not in keyboard


def test_admin_orders_submenu_contains_order_actions_and_navigation():
    markup = admin_orders_menu("en")
    keyboard = [[button.text for button in row] for row in markup.keyboard]

    assert [t("en", "admin_view_pending"), t("en", "admin_unpaid_orders")] in keyboard
    assert [t("en", "admin_view_all_orders"), t("en", "admin_export_orders")] in keyboard
    assert [t("en", "admin_menu_back")] in keyboard
    assert [t("en", "back")] not in keyboard


def test_admin_statistics_submenu_contains_statistics_actions_and_navigation():
    markup = admin_statistics_menu("en")
    keyboard = [[button.text for button in row] for row in markup.keyboard]

    assert [t("en", "admin_today_summary"), t("en", "admin_this_month")] in keyboard
    assert [t("en", "admin_top_products")] in keyboard
    assert [t("en", "admin_menu_back")] in keyboard
    assert [t("en", "back")] not in keyboard


def test_admin_products_submenu_contains_product_actions_and_navigation():
    markup = admin_products_menu("en")
    keyboard = [[button.text for button in row] for row in markup.keyboard]

    assert [t("en", "admin_view_all_products"), t("en", "admin_add_product")] in keyboard
    assert [t("en", "admin_stock_alerts")] in keyboard
    assert [t("en", "admin_menu_back")] in keyboard
    assert [t("en", "back")] not in keyboard


def test_admin_customers_submenu_contains_customer_actions_and_navigation():
    markup = admin_customers_menu("en")
    keyboard = [[button.text for button in row] for row in markup.keyboard]

    assert [t("en", "admin_view_all_customers"), t("en", "admin_top_customers")] in keyboard
    assert [t("en", "admin_menu_back")] in keyboard
    assert [t("en", "back")] not in keyboard


def test_non_admin_users_do_not_see_admin_actions():
    markup = main_menu("en", is_admin=False)
    keyboard = [[button.text for button in row] for row in markup.keyboard]

    assert [t("en", "admin_panel")] not in keyboard
    assert [t("en", "unpaid_list"), t("en", "pending_list")] not in keyboard
    assert [t("en", "today_report")] not in keyboard
