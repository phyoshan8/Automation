from __future__ import annotations

import re
from telegram import ReplyKeyboardMarkup

TEXT = {
    "en": {
        "choose_language": "Please choose language / ဘာသာစကားရွေးပါ",
        "language_saved": "Language saved ✅",
        "welcome": "Hello 👋\nClothing Order Bot is ready.",
        "add_order": "➕ Add Order",
        "unpaid_list": "📋 Unpaid List",
        "pending_list": "🚚 Pending Delivery",
        "today_report": "📊 Today Report",
        "admin_panel": "🛠️ Admin Panel",
        "settings": "⚙️ Settings",
        "language": "🌐 Language",
        "back": "⬅️ Back",
        "confirm": "✅ Confirm",
        "change": "✏️ Change",
        "cancel": "❌ Cancel",
        "ask_name": "Customer name?",
        "ask_phone": "Phone number?",
        "ask_item": "Item? Example: Dress, T-shirt",
        "ask_size": "Size? Example: S, M, L, XL, Free Size",
        "ask_color": "Color?",
        "ask_quantity": "Quantity? Example: 1 or 2",
        "ask_amount": "Amount? Example: 45000",
        "ask_payment_status": "Choose payment status.",
        "ask_payment_method": "Choose payment method.",
        "ask_delivery_status": "Choose delivery status.",
        "ask_note": "Address/Note? Optional — you can leave it blank.",
        "invalid_quantity": "Quantity must be a number. Example: 2",
        "invalid_amount": "Amount must be a number. Example: 45000",
        "correct_question": "Is this correct?",
        "invalid_key": "Invalid key ❌\nPlease enter one of: Cus, Ph, Item, Size, Color, Qty, Amt, Pay, Method, Del, Note",
        "enter_new_value": "Enter new value for {field}.",
        "cancelled": "Cancelled. Back to main menu.",
        "settings_title": "Settings: choose what to change.",
        "admin_panel_title": "Admin panel: choose an admin action.",
        "admin_access_denied": "Admin only ❌",
        "admin_orders": "📦 Orders",
        "admin_statistics": "📊 Statistics",
        "admin_products": "🛍️ Products",
        "admin_customers": "👥 Customers",
        "admin_menu_back": "⬅️ Admin Menu",
        "admin_orders_title": "Orders: choose an action.",
        "admin_statistics_title": "Statistics: choose an action.",
        "admin_products_title": "Products: choose an action.",
        "admin_customers_title": "Customers: choose an action.",
        "admin_view_pending": "View Pending",
        "admin_unpaid_orders": "Unpaid Orders",
        "admin_view_all_orders": "View All",
        "admin_export_orders": "Export Orders",
        "admin_today_summary": "Today Summary",
        "admin_this_month": "This Month",
        "admin_top_products": "Top Products",
        "admin_view_all_products": "View All Products",
        "admin_add_product": "Add Product",
        "admin_stock_alerts": "Stock Alerts",
        "admin_view_all_customers": "View All Customers",
        "admin_top_customers": "Top Customers",
        "admin_coming_soon": "This admin feature is coming soon.",
        "order_in_progress_blocked": "You are already adding an order. Finish or cancel first.",
        "order_wizard_title": "Add Order",
        "order_wizard_step": "Step",
        "order_wizard_answers": "Current answers:",
        "order_wizard_no_answers": "- none yet",
        "order_wizard_preview": "Order Preview",
        "order_use_buttons": "Please use the wizard buttons for this step.",
    },
    "my": {
        "choose_language": "ဘာသာစကားရွေးပါ။",
        "language_saved": "ဘာသာစကား သိမ်းပြီးပါပြီ ✅",
        "welcome": "မင်္ဂလာပါ 👋\nClothing Order Bot အသင့်ဖြစ်ပါပြီ။",
        "add_order": "➕ အော်ဒါထည့်ရန်",
        "unpaid_list": "📋 မရှင်းရစာရင်း",
        "pending_list": "🚚 ပို့ရန်စာရင်း",
        "today_report": "📊 ဒီနေ့ Report",
        "admin_panel": "🛠️ Admin Panel",
        "settings": "⚙️ Settings / ဘာသာစကား",
        "language": "🌐 ဘာသာစကား",
        "back": "⬅️ နောက်သို့",
        "confirm": "✅ အတည်ပြု",
        "change": "✏️ ပြင်မယ်",
        "cancel": "❌ မလုပ်တော့ပါ",
        "ask_name": "Customer နာမည် ရိုက်ပါ။",
        "ask_phone": "ဖုန်းနံပါတ် ရိုက်ပါ။",
        "ask_item": "ပစ္စည်းအမည် ရိုက်ပါ။ ဥပမာ Dress, T-shirt",
        "ask_size": "အရွယ်အစား ရိုက်ပါ။ ဥပမာ S, M, L, XL, Free Size",
        "ask_color": "အရောင် ရိုက်ပါ။",
        "ask_quantity": "အရေအတွက် ရိုက်ပါ။ ဥပမာ 1 သို့မဟုတ် 2",
        "ask_amount": "ငွေပမာဏ ရိုက်ပါ။ ဥပမာ 45000",
        "ask_payment_status": "Payment Status ရွေးပါ။",
        "ask_payment_method": "Payment Method ရွေးပါ။",
        "ask_delivery_status": "Delivery Status ရွေးပါ။",
        "ask_note": "Address/Note ရှိရင် ရိုက်ပါ။ မရှိရင် blank ထားလို့ရပါတယ်။",
        "invalid_quantity": "အရေအတွက်ကို number နဲ့ပဲ ရိုက်ပါ။ ဥပမာ 2",
        "invalid_amount": "ငွေပမာဏကို number နဲ့ပဲ ရိုက်ပါ။ ဥပမာ 45000",
        "correct_question": "အချက်အလက်မှန်ပါသလား?",
        "invalid_key": "Short key မှားနေပါတယ် ❌\nCus, Ph, Item, Size, Color, Qty, Amt, Pay, Method, Del, Note ထဲက တစ်ခု ရိုက်ပါ။",
        "enter_new_value": "{field} အတွက် value အသစ် ရိုက်ပါ။",
        "cancelled": "မလုပ်တော့ပါ။ Main menu ပြန်သွားပါမယ်။",
        "settings_title": "Settings: ပြင်ချင်တာကို ရွေးပါ။",
        "admin_panel_title": "Admin panel: admin action တစ်ခု ရွေးပါ။",
        "admin_access_denied": "Admin only ❌",
        "admin_orders": "📦 အော်ဒါများ",
        "admin_statistics": "📊 စာရင်းချုပ်",
        "admin_products": "🛍️ ပစ္စည်းများ",
        "admin_customers": "👥 Customer များ",
        "admin_menu_back": "⬅️ Admin Menu",
        "admin_orders_title": "Orders: လုပ်ချင်တာကို ရွေးပါ။",
        "admin_statistics_title": "Statistics: ကြည့်ချင်တာကို ရွေးပါ။",
        "admin_products_title": "Products: လုပ်ချင်တာကို ရွေးပါ။",
        "admin_customers_title": "Customers: ကြည့်ချင်တာကို ရွေးပါ။",
        "admin_view_pending": "ပို့ရန်ကျန်",
        "admin_unpaid_orders": "မရှင်းရစာရင်း",
        "admin_view_all_orders": "အားလုံးကြည့်ရန်",
        "admin_export_orders": "Export ထုတ်ရန်",
        "admin_today_summary": "ဒီနေ့စာရင်းချုပ်",
        "admin_this_month": "ဒီလစာရင်း",
        "admin_top_products": "အရောင်းကောင်းပစ္စည်းများ",
        "admin_view_all_products": "ပစ္စည်းအားလုံး",
        "admin_add_product": "ပစ္စည်းထည့်ရန်",
        "admin_stock_alerts": "Stock သတိပေးချက်",
        "admin_view_all_customers": "Customer အားလုံး",
        "admin_top_customers": "အများဆုံးဝယ်သူများ",
        "admin_coming_soon": "ဒီ admin feature ကို မကြာခင် ထည့်ပါမယ်။",
        "order_in_progress_blocked": "အော်ဒါထည့်နေဆဲ ဖြစ်ပါတယ်။ အရင်ဆုံး ပြီးအောင်လုပ်ပါ သို့မဟုတ် cancel လုပ်ပါ။",
        "order_wizard_title": "အော်ဒါထည့်ရန်",
        "order_wizard_step": "အဆင့်",
        "order_wizard_answers": "လက်ရှိအဖြေများ:",
        "order_wizard_no_answers": "- မရှိသေးပါ",
        "order_wizard_preview": "Order Preview",
        "order_use_buttons": "ဒီအဆင့်အတွက် wizard button တွေကိုပဲ သုံးပါ။",
    },
}

BUTTONS = {
    "add_order": {"➕ Add Order", "➕ အော်ဒါထည့်ရန်", "➕ Add Order / အော်ဒါထည့်ရန်"},
    "unpaid_list": {"📋 Unpaid List", "📋 မရှင်းရစာရင်း", "📋 Unpaid List / မရှင်းရစာရင်း"},
    "pending_list": {"🚚 Pending Delivery", "🚚 ပို့ရန်စာရင်း", "🚚 Pending / ပို့ရန်စာရင်း"},
    "today_report": {"📊 Today Report", "📊 ဒီနေ့ Report", "📊 Today Report / ဒီနေ့ Report"},
    "admin_panel": {"🛠️ Admin Panel"},
    "admin_orders": {"📦 Orders", "📦 အော်ဒါများ", "📦 Orders / အော်ဒါများ"},
    "admin_statistics": {"📊 Statistics", "📊 စာရင်းချုပ်", "📊 Statistics / စာရင်းချုပ်"},
    "admin_products": {"🛍️ Products", "🛍️ ပစ္စည်းများ", "🛍️ Products / ပစ္စည်းများ"},
    "admin_customers": {"👥 Customers", "👥 Customer များ", "👥 Customers / Customer များ"},
    "admin_menu_back": {"⬅️ Admin Menu"},
    "admin_view_pending": {"View Pending", "ပို့ရန်ကျန်", "View Pending / ပို့ရန်ကျန်"},
    "admin_unpaid_orders": {"Unpaid Orders", "မရှင်းရစာရင်း", "Unpaid Orders / မရှင်းရစာရင်း"},
    "admin_view_all_orders": {"View All", "အားလုံးကြည့်ရန်", "View All / အားလုံးကြည့်ရန်"},
    "admin_export_orders": {"Export Orders", "Export ထုတ်ရန်", "Export Orders / Export ထုတ်ရန်"},
    "admin_today_summary": {"Today Summary", "ဒီနေ့စာရင်းချုပ်", "Today Summary / ဒီနေ့စာရင်းချုပ်"},
    "admin_this_month": {"This Month", "ဒီလစာရင်း", "This Month / ဒီလစာရင်း"},
    "admin_top_products": {"Top Products", "အရောင်းကောင်းပစ္စည်းများ", "Top Products / အရောင်းကောင်းပစ္စည်းများ"},
    "admin_view_all_products": {"View All Products", "ပစ္စည်းအားလုံး", "View All Products / ပစ္စည်းအားလုံး"},
    "admin_add_product": {"Add Product", "ပစ္စည်းထည့်ရန်", "Add Product / ပစ္စည်းထည့်ရန်"},
    "admin_stock_alerts": {"Stock Alerts", "Stock သတိပေးချက်", "Stock Alerts / Stock သတိပေးချက်"},
    "admin_view_all_customers": {"View All Customers", "Customer အားလုံး", "View All Customers / Customer အားလုံး"},
    "admin_top_customers": {"Top Customers", "အများဆုံးဝယ်သူများ", "Top Customers / အများဆုံးဝယ်သူများ"},
    "settings": {"⚙️ Settings", "⚙️ Settings / ဘာသာစကား"},
    "language": {"🌐 Language", "🌐 ဘာသာစကား"},
    "back": {"⬅️ Back", "⬅️ နောက်သို့"},
    "confirm": {"✅ Confirm", "✅ အတည်ပြု"},
    "change": {"✏️ Change", "✏️ ပြင်မယ်"},
    "cancel": {"❌ Cancel", "❌ မလုပ်တော့ပါ", "Cancel / မလုပ်တော့ပါ"},
}


def t(lang: str | None, key: str, **kwargs) -> str:
    lang = lang if lang in TEXT else "en"
    value = TEXT[lang].get(key, TEXT["en"].get(key, key))
    return value.format(**kwargs)


def button_regex(name: str) -> str:
    return "^(" + "|".join(re.escape(x) for x in BUTTONS[name]) + ")$"


def main_menu(lang: str, *, is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [t(lang, "add_order")],
        [t(lang, "settings")],
    ]
    if is_admin:
        rows.insert(1, [t(lang, "admin_panel")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def admin_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [t(lang, "admin_orders"), t(lang, "admin_statistics")],
            [t(lang, "admin_products"), t(lang, "admin_customers")],
            [t(lang, "back")],
        ],
        resize_keyboard=True,
    )


def admin_orders_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [t(lang, "admin_view_pending"), t(lang, "admin_unpaid_orders")],
            [t(lang, "admin_view_all_orders"), t(lang, "admin_export_orders")],
            [t(lang, "admin_menu_back")],
        ],
        resize_keyboard=True,
    )


def admin_statistics_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [t(lang, "admin_today_summary"), t(lang, "admin_this_month")],
            [t(lang, "admin_top_products")],
            [t(lang, "admin_menu_back")],
        ],
        resize_keyboard=True,
    )


def admin_products_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [t(lang, "admin_view_all_products"), t(lang, "admin_add_product")],
            [t(lang, "admin_stock_alerts")],
            [t(lang, "admin_menu_back")],
        ],
        resize_keyboard=True,
    )


def admin_customers_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [t(lang, "admin_view_all_customers"), t(lang, "admin_top_customers")],
            [t(lang, "admin_menu_back")],
        ],
        resize_keyboard=True,
    )


def language_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([["English", "မြန်မာ"]], resize_keyboard=True, one_time_keyboard=True)


def settings_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([[t(lang, "language")], [t(lang, "back")]], resize_keyboard=True)


def confirm_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([[t(lang, "confirm"), t(lang, "change")], [t(lang, "cancel")]], resize_keyboard=True)
