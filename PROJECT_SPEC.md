# Project Specification — Telegram Clothing Order Bot

## Product Identity

- **What:** A Telegram bot for Myanmar clothing sellers to manage customer orders
- **Who:** Phone-only sellers operating online clothing shops in Myanmar
- **Platform:** Telegram (no web UI — sellers use bot buttons, not spreadsheets)
- **Model:** One bot instance per client (seller shop)
- **Languages:** English and Burmese (မြန်မာ)

---

## Tech Stack

### Runtime

| Component | Technology | Version |
|-----------|-----------|---------|
| Language | Python | 3.13 |
| Bot Framework | python-telegram-bot | 22.8 |
| Async Runtime | asyncio (via python-telegram-bot) | built-in |
| Config | python-dotenv | 1.2.2 |
| Validation | pydantic | 2.13.4 |
| Testing | pytest | 9.1.1 |

### Data Layer

| Component | Technology | Role |
|-----------|-----------|------|
| Primary Database | Supabase (PostgreSQL) | Source of truth for orders, users, settings |
| Database Client | supabase-py | 2.31.0 |
| Export Mirror | Google Sheets | Optional read-only export destination |
| Sheets Client | gspread | 6.2.1 |
| Auth (Google) | google-auth + service account | OAuth2 for Sheets API |

### Storage Architecture

```
Storage Protocol (src/storage.py)
  │
  ├── SupabaseStorage      — primary, reads/writes PostgreSQL
  ├── GoogleSheetsStorage  — legacy fallback, reads/writes Sheets
  ├── GoogleSheetsExporter — write-only mirror (export target)
  └── MirroredStorage      — decorator: writes to primary + mirror
```

Factory (`build_storage`) decides which to instantiate based on `.env`:
- `STORAGE_BACKEND=supabase` → SupabaseStorage (optionally wrapped in MirroredStorage)
- `STORAGE_BACKEND=sheets` → GoogleSheetsStorage (legacy)

### Deployment

| Component | Technology |
|-----------|-----------|
| Hosting | Linux VPS (systemd service) |
| Service File | `deploy/telegram-clothing-order-bot.service` |
| Process Manager | systemd |
| Python Env | venv (.venv) |

### Project Layout

```
telegram-clothing-order-bot/
├── PROJECT_SPEC.md              This file
├── Architecture.md              Code-level architecture guide
├── README.md                    Project overview
├── AGENTS.md                    AI agent conventions
├── requirements.txt             Python dependencies
├── .env.example                 Config template
├── .gitignore
├── deploy/
│   └── telegram-clothing-order-bot.service
├── supabase/
│   └── schema.sql               Database DDL
├── src/
│   ├── bot.py                   Telegram handlers + order wizard
│   ├── config.py                Settings loader
│   ├── i18n.py                  English/Burmese translations
│   ├── reports.py               Message formatting
│   ├── storage.py               Storage Protocol
│   ├── storage_factory.py       Build storage from settings
│   ├── storage_supabase.py      Supabase implementation
│   ├── storage_sheets.py        Sheets storage + exporter
│   ├── storage_mirror.py        MirroredStorage decorator
│   ├── sync_supabase_to_sheets.py  Batch sync script
│   ├── sheet_setup.py           Sheets tab/header initializer
│   └── services/
│       ├── orders.py            OrderService (normalize + save)
│       └── admin.py             AdminService (role check + reports)
└── tests/
    ├── conftest.py
    ├── test_bot_admin_gate.py
    ├── test_bot_order_wizard.py
    ├── test_config.py
    ├── test_admin_menu.py
    ├── test_admin_service.py
    ├── test_order_service.py
    ├── test_reports.py
    ├── test_storage_contract.py
    ├── test_storage_factory.py
    ├── test_storage_mirror.py
    ├── test_storage_sheets_exporter.py
    ├── test_storage_supabase.py
    └── test_sync_supabase_to_sheets.py
```

---

## Configuration

All secrets and settings via `.env` (never committed):

| Variable | Required | Description |
|----------|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | Always | Bot token from BotFather |
| `STORAGE_BACKEND` | Always | `supabase` (default: `sheets`) |
| `SUPABASE_URL` | If supabase | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | If supabase | Service role API key |
| `GOOGLE_SHEET_ID` | If sheets or export | Google Spreadsheet ID |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | If sheets or export | Path to service account JSON |
| `GOOGLE_SHEETS_EXPORT_ENABLED` | Optional | `true` to enable Sheets mirror |
| `GOOGLE_SHEET_TAB` | Optional | Orders tab name (default: `Orders`) |
| `TIMEZONE` | Optional | Report timezone (default: `Asia/Yangon`) |

---

## Feature Requirements

### Seller Flow (Customer-Facing)

#### 1. Language Selection [DONE]

On first `/start`, seller picks English or Burmese.

**Acceptance Criteria:**
- Language persists across sessions (stored in Supabase `user_settings`)
- All menus and messages follow chosen language
- Can change from Settings → Language

#### 2. Add Order Wizard [DONE]

Seller taps "Add Order", enters 11 fields through a single editable message.

**Acceptance Criteria:**
- Each step shows: field emoji + name + current value + question
- Step counter shows progress (e.g., 3/11)
- Back/Cancel available at every step
- Choice fields use inline buttons (Payment Status, Payment Method, Delivery Status)
- Text fields accept typed input
- Preview shown after last step with Confirm/Change/Cancel
- Order saved only after Confirm
- All menu buttons blocked during active wizard (shows "order in progress")
- User's typed answers are deleted from chat to keep it clean

**Fields Collected:**
1. Customer Name (text)
2. Phone (text)
3. Item (text)
4. Size (text)
5. Color (text)
6. Quantity (text, numeric validated)
7. Amount (text, numeric validated)
8. Payment Status (choice: Paid, Unpaid, COD, Deposit)
9. Payment Method (choice: KPay, Wave, AYA Pay, CB Pay, Cash, Other)
10. Delivery Status (choice: Pending, Delivered, Pickup, Cancelled, Returned)
11. Address/Note (text, optional)

#### 3. Unpaid List [DONE]

Seller taps "Unpaid List" → sees orders with Unpaid/COD/Deposit payment status.

#### 4. Pending Delivery [DONE]

Seller taps "Pending Delivery" → sees orders with Pending delivery status.

#### 5. Today Report [DONE]

Seller taps "Today Report" → sees today's totals (orders, amount, unpaid, pending).

#### 6. Cancel Active Order [DONE]

Tapping Cancel during wizard clears order state and returns to main menu.

---

### Admin Features

#### 7. Admin Role Gating [DONE]

Admin status determined by `user_settings.role == "admin"` in Supabase.

**Acceptance Criteria:**
- Non-admin users see no admin buttons in main menu
- Admin users see "🛠️ Admin Panel" button
- Admin panel has submenus: Orders, Statistics, Products, Customers
- Non-admin tapping admin actions gets "Admin only ❌"

#### 8. Order Status Management [TODO]

Admin can change order status through its lifecycle.

**Lifecycle:** `pending → confirmed → shipped → delivered` (any → `cancelled`)

**Acceptance Criteria:**
- Admin sees all orders with current status badge
- Tap order → see full details → choose new status
- Status change updates Supabase immediately
- Sheets mirror reflects status change if export enabled
- Cancelled orders are excluded from active lists

#### 9. Statistics / Analytics [TODO]

Admin sees revenue and order metrics.

**Acceptance Criteria:**
- Time filters: Today / This Week / This Month
- Shows: total revenue (MMK), order count, breakdown by status
- Top 5 most-ordered items with quantity
- Average order value
- Repeat vs new customer count

#### 10. Customer Management [TODO]

Admin can view and manage customers.

**Acceptance Criteria:**
- List all customers: name, phone, total orders, total spent
- Sort by: most orders, most spent, most recent
- Tap customer → see their full order history
- Ban/unban customer (prevents new orders)
- Banned customer gets friendly message when trying to order

#### 11. Product Management [TODO]

Admin can manage the product catalog.

**Acceptance Criteria:**
- Add product: name, price, available sizes, colors, stock quantity
- Edit product details
- Activate/deactivate products (in_stock toggle)
- Stock alert when quantity drops below threshold (configurable)
- Out-of-stock products hidden from order wizard Item field

#### 12. Export / Reports [TODO]

Admin can export data to Google Sheets or view filtered reports.

**Acceptance Criteria:**
- Orders by date range (seller picks start/end date)
- Revenue by month summary
- Pending orders only (for delivery planning)
- Customer list export
- Product sales summary export
- All exports go to Google Sheets (admin-triggered, not automatic)

#### 13. Notifications / Alerts [TODO]

Admin receives proactive Telegram messages for key events.

**Acceptance Criteria:**
- New order created → admin gets message with order summary within 5 seconds
- Order cancelled → admin gets alert with reason
- Stock below threshold → admin gets warning with product name + remaining qty

---

## Non-Functional Requirements

| Requirement | Target |
|-------------|--------|
| Response time | All bot responses under 3 seconds |
| Device support | Works on low-end Android with spotty 3G |
| Languages | English + Burmese for all user-facing text |
| Platform | Phone-only sellers, no desktop/web dependency |
| Data isolation | One Supabase project per client |
| Reliability | Mirror export failure must not block primary save |
| Testing | All storage/service logic covered by unit tests |

---

## Out of Scope (v1)

- Multi-language beyond English/Burmese
- Customer self-service (order tracking, history)
- Payment gateway integration (KBZPay/WavePay API)
- Inventory barcode scanning
- Web admin dashboard
- Multi-shop per single bot instance
- Customer-facing order status queries
- Real-time WebSocket updates (polling is sufficient)
- File/photo uploads for products
