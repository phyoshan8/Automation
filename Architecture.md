# Architecture Overview — Telegram Clothing Order Bot

This document explains the code-level architecture of the project for a new architect joining the project.

## Core Purpose

This project is a Python Telegram bot for clothing sellers. Users enter customer orders through Telegram. Orders are saved to a storage backend, currently Supabase as the intended source of truth, with optional Google Sheets export/mirroring.

High-level shape:

```text
Telegram user
  ↓
src/bot.py
  ↓
Service layer
  - OrderService
  - AdminService
  ↓
Storage abstraction
  - SupabaseStorage
  - GoogleSheetsStorage
  - MirroredStorage
  ↓
External systems
  - Supabase
  - optional Google Sheets
```

## Main Entry Point

The runtime entry point is `src/bot.py`.

`main()` does the application boot:

1. Loads settings using `load_settings()`.
2. Builds storage using `build_storage(settings)`.
3. Calls `storage.setup()`.
4. Creates the Telegram application.
5. Stores shared objects in `app.bot_data`.
6. Registers conversation handlers and menu handlers.
7. Starts polling Telegram.

Important boot path:

```text
src/bot.py
  main()
    ↓
src/config.py
  load_settings()
    ↓
src/storage_factory.py
  build_storage(settings)
    ↓
src/bot.py
  Telegram handlers are registered
```

## Configuration Layer

File: `src/config.py`

Main object: `Settings`

Important fields:

- `telegram_bot_token`
- `storage_backend`
- `google_sheet_id`
- `google_service_account_file`
- `google_sheet_tab`
- `timezone`
- `supabase_url`
- `supabase_service_role_key`
- `google_sheets_export_enabled`

The config is loaded from environment variables, usually `.env`.

Important behavior:

If `STORAGE_BACKEND=sheets`:

- Google Sheet ID is required.
- Google service account file is required.

If `STORAGE_BACKEND=supabase`:

- Supabase URL is required.
- Supabase service role key is required.
- Google Sheet config is only required if `GOOGLE_SHEETS_EXPORT_ENABLED=true`.

So architecturally, the app supports two storage modes:

1. Sheets as primary storage.
2. Supabase as primary storage.

From the current product direction, Supabase should be considered the real production source of truth.

## Storage Factory

File: `src/storage_factory.py`

Function: `build_storage(settings)`

This decides which storage implementation the rest of the app uses.

Current logic:

- If backend is `sheets`, return `GoogleSheetsStorage`.
- If backend is `supabase`, create `SupabaseStorage`.
- If Supabase plus Google Sheets export is enabled, wrap Supabase in `MirroredStorage`.

Important code path:

```text
build_storage(settings)
  ↓
if storage_backend == "supabase":
  primary = SupabaseStorage(settings)
  if google_sheets_export_enabled:
    return MirroredStorage(primary, GoogleSheetsExporter(settings))
  return primary
```

This is a useful architectural pattern because the bot and services do not need to know whether storage is Supabase, Sheets, or mirrored.

## Storage Interface

File: `src/storage.py`

This defines the expected storage contract using a Python `Protocol`.

Methods expected by the app:

- `setup()`
- `append_order(order)`
- `unpaid_orders()`
- `pending_delivery_orders()`
- `today_report()`
- `get_user_language(telegram_user_id)`
- `get_user_role(telegram_user_id)`
- `set_user_language(...)`

The bot and services rely on these methods, not on a specific database.

Architectural meaning: storage is pluggable. You can replace Supabase with another backend if the new backend implements this contract.

## Bot / Interface Layer

File: `src/bot.py`

This is the largest and most important file.

It handles:

- Telegram commands
- Telegram reply keyboards
- Inline wizard buttons
- Conversation states
- User language detection
- Admin gating
- Order creation flow
- Admin reports

The Telegram library used is `python-telegram-bot`.

Conversation states are defined near the top of `src/bot.py`.

Examples:

- `ASK_NAME`
- `ASK_PHONE`
- `ASK_ITEM`
- `ASK_QUANTITY`
- `ASK_PAYMENT_STATUS`
- `ASK_CONFIRM`

These are integer states used by `ConversationHandler`.

## Main User Journeys in `src/bot.py`

### 1. Start / Language Flow

Relevant functions:

- `start()`
- `choose_language()`
- `get_lang()`

Flow:

```text
Telegram /start
  ↓
start()
  ↓
If no language saved:
  ask user to choose language
else:
  show main menu
```

When the user picks language:

```text
choose_language()
  ↓
gets Telegram user identity
  ↓
calls storage.set_user_language(...)
  ↓
saves language in context.user_data
  ↓
shows main menu
```

Language is stored per Telegram user.

### 2. Main Menu

Relevant functions:

- `main_menu_for()` in `src/bot.py`
- `main_menu()` in `src/i18n.py`

The menu changes depending on whether the user is admin.

Admin check:

```text
is_admin_user(update, context)
  ↓
admin_service_from_context(context).is_admin_user(user.id)
```

Admin status comes from storage, usually Supabase `user_settings.role`.

So the admin menu is data-driven from Supabase.

### 3. Add Order Wizard

This is the central workflow.

The wizard definition is `ORDER_WIZARD_STEPS` in `src/bot.py`.

Each step has:

- field name
- translation key for the question
- type: text or choice
- conversation state
- optional choices

Example step:

Customer Name:

- field: `Customer Name`
- question key: `ask_name`
- kind: `text`
- state: `ASK_NAME`

Payment Status:

- field: `Payment Status`
- question key: `ask_payment_status`
- kind: `choice`
- state: `ASK_PAYMENT_STATUS`
- choices: Paid, Unpaid, COD, Deposit

Order creation flow:

```text
User taps Add Order
  ↓
begin_order()
  ↓
initialize context.user_data["order"] = {}
  ↓
send first wizard message
  ↓
save message ID and chat ID
  ↓
return ASK_NAME
```

Then for text steps:

```text
User sends text
  ↓
corresponding handler, for example ask_phone()
  ↓
calls handle_text_step()
  ↓
stores value in context.user_data["order"]
  ↓
deletes user answer if possible
  ↓
edits the original wizard message
  ↓
moves to next state
```

For choice steps:

```text
User taps inline button
  ↓
handle_wizard_callback()
  ↓
reads callback data like wizard:choice:Paid
  ↓
stores selected value
  ↓
edits same wizard message
  ↓
moves to next step
```

At preview:

```text
All fields collected
  ↓
show preview
  ↓
user taps confirm
  ↓
finish_order()
  ↓
OrderService.create_order(order)
  ↓
storage saves the order
  ↓
bot replies with saved message
```

The design goal is a single editable wizard message instead of many separate bot messages.

## Order State During Conversation

Temporary in-memory state is stored in `context.user_data`.

Important keys:

- `order`
- `order_step`
- `order_message_id`
- `order_chat_id`
- `order_mode`
- `edit_key`

This state is per Telegram user conversation.

It is not the permanent database. Permanent data is saved only after confirmation.

## Service Layer

Files:

- `src/services/orders.py`
- `src/services/admin.py`

### OrderService

File: `src/services/orders.py`

Main responsibilities:

- Normalize quantity.
- Normalize amount.
- Ensure default status is `Open`.
- Delegate save to storage.

Important methods:

```text
prepare_order(order)
  ↓
normalizes:
- Quantity
- Amount
- Status

create_order(order)
  ↓
calls self.storage.append_order(prepared_order)
```

Architectural meaning: `OrderService` is a thin business logic layer between bot UI and storage.

### AdminService

File: `src/services/admin.py`

Main responsibilities:

- Check admin role.
- Fetch reports/lists from storage.

Important methods:

- `is_admin_user(telegram_user_id)`
- `today_report()`
- `unpaid_orders()`
- `pending_delivery_orders()`

Admin role logic:

`get_user_role(telegram_user_id)` is read from storage. If role equals `admin`, the user is admin.

## Storage Implementations

### 1. Supabase Storage

File: `src/storage_supabase.py`

Class: `SupabaseStorage`

This is the intended production database layer.

Main tables used:

- `orders`
- `user_settings`

Main methods:

```text
append_order(order)
  ↓
converts UI/order dict into Supabase column names
  ↓
inserts into orders
  ↓
returns result converted back to sheet-style field names
```

Example conversion:

| Bot/service field | Supabase column |
| --- | --- |
| `Customer Name` | `customer_name` |
| `Payment Status` | `payment_status` |
| `Address/Note` | `address_note` |

Why it converts back:
The rest of the app expects display/report rows with names like `Customer Name`, `Amount`, and `Payment Status`.

Important Supabase methods:

- `append_order()`
- `unpaid_orders()`
- `pending_delivery_orders()`
- `today_report()`
- `list_all_orders()`
- `get_user_language()`
- `get_user_role()`
- `set_user_language()`

Architectural note: `SupabaseStorage` acts as an anti-corruption layer. It hides Supabase column names from the bot layer.

### 2. Google Sheets Storage

File: `src/storage_sheets.py`

Class: `GoogleSheetsStorage`

This is the older/direct Sheets backend.

It supports the same storage contract:

- append order
- list unpaid orders
- list pending delivery
- today report
- user language storage

It uses:

- `gspread`
- Google service account credentials

This backend treats Google Sheets as the database.

For future production architecture, this should probably remain legacy/fallback, while Supabase is preferred.

### 3. Google Sheets Exporter

File: `src/storage_sheets.py`

Class: `GoogleSheetsExporter`

This is different from `GoogleSheetsStorage`.

`GoogleSheetsStorage` means Google Sheets is the database.

`GoogleSheetsExporter` means Google Sheets is only an export destination.

Important method:

- `export_order(row)`

Behavior:

- Builds row values using the fixed `HEADERS`.
- Checks if order ID already exists in the sheet.
- If found, updates that row.
- If not found, appends a new row.

This helps avoid duplicate rows when re-syncing.

### 4. Mirrored Storage

File: `src/storage_mirror.py`

Class: `MirroredStorage`

This wraps a primary storage and a mirror/exporter.

Important method:

- `append_order(order)`

Flow:

```text
save to primary storage
  ↓
try exporting saved row to mirror
  ↓
if mirror fails, log exception
  ↓
still return saved primary row
```

Architectural meaning: Supabase save is the source of truth. Google Sheets export failure should not break order creation.

This is the correct pattern for the desired architecture.

## Reporting Layer

File: `src/reports.py`

This file formats data into human-readable Telegram messages.

Responsibilities:

- Format money as MMK.
- Render order preview.
- Render saved order message.
- Render order list rows.
- Render today report.

Important functions:

- `money(value)`
- `order_preview(order, lang)`
- `saved_message(row, lang)`
- `list_message(title, rows, empty_text)`
- `today_report_message(report, lang)`

Architectural note: this separates message formatting from database logic, which is good.

## Internationalization / Button Definitions

File: `src/i18n.py`

Responsibilities:

- Store English and Myanmar text.
- Store button labels.
- Generate menus.
- Generate regexes for matching button text.

Important items:

- `TEXT`: translation dictionary.
- `BUTTONS`: button label sets.
- `t(lang, key, **kwargs)`: translation lookup.
- `button_regex(name)`: creates a regex so handlers can match English/Myanmar button text.
- `main_menu(lang, is_admin=False)`: builds Telegram reply keyboard and includes admin options only when user is admin.

Architectural note: this file controls most user-facing labels. If the product UX changes, many labels change here.

## Sync Script

File: `src/sync_supabase_to_sheets.py`

Purpose: one-off/manual export from Supabase into Google Sheets.

Main function:

- `sync_all_orders(settings, storage=None, exporter=None)`

Flow:

```text
load all orders from Supabase
  ↓
setup Google Sheet
  ↓
export each row
  ↓
return count
```

This is useful for:

- initial migration
- rebuilding Google Sheets
- giving the client a spreadsheet copy

It should not be treated as the main runtime path.

## Runtime Data Flow: Order Creation

```text
Telegram user taps Add Order
  ↓
src/bot.py::begin_order
  ↓
bot starts conversation and stores temporary state in context.user_data
  ↓
user answers fields
  ↓
handle_text_step or handle_wizard_callback
  ↓
all answers collected
  ↓
preview shown
  ↓
user confirms
  ↓
finish_order
  ↓
OrderService.create_order
  ↓
OrderService.prepare_order
  ↓
storage.append_order
  ↓
if Supabase backend:
    SupabaseStorage.append_order
    inserts into Supabase orders
  ↓
if mirror enabled:
    MirroredStorage.append_order
    exports saved row to Google Sheets
  ↓
bot sends Saved message
```

## Runtime Data Flow: Admin Report

```text
Admin taps Unpaid List / Pending Delivery / Today Report
  ↓
bot handler checks/admin menu access
  ↓
AdminService
  ↓
storage query
  ↓
Supabase returns rows/report
  ↓
reports.py formats message
  ↓
Telegram bot replies
```

## Admin Authorization Flow

```text
Telegram user
  ↓
is_admin_user(update, context)
  ↓
AdminService.is_admin_user(user.id)
  ↓
storage.get_user_role(telegram_user_id)
  ↓
Supabase user_settings.role
  ↓
if role == admin, show/admin allow
```

This means admin permissions are not hardcoded in the bot.

They live in Supabase.

That is good for a client system because admins can be added or removed by updating data, not code.

## Tests

Test files are under `tests/`.

Current test coverage appears focused on:

- config loading
- storage factory selection
- Supabase storage behavior
- mirrored storage
- admin menu/admin gate
- order wizard behavior
- Google Sheets exporter
- Supabase-to-Sheets sync

From an architect's view, the tests are mostly unit tests with fake services/storage, which is appropriate for this project size.

## Architectural Strengths

### 1. Storage abstraction exists

`src/storage.py` defines a contract, and the rest of the app mostly talks through that contract.

This makes backend switching possible.

### 2. Supabase can be primary while Sheets is optional export

`MirroredStorage` is the right design for “Supabase first, Sheets copy second.”

### 3. Admin role is data-driven

Admin role comes from storage, not hardcoded Telegram IDs.

### 4. Service layer exists

`OrderService` and `AdminService` are small, but they provide a useful boundary between bot UI and storage.

### 5. Reporting formatting is separated

`reports.py` keeps display formatting out of storage code.

### 6. Language support is centralized

`i18n.py` makes English/Myanmar support manageable.

## Current Architecture Risks / Watch Points

### 1. `src/bot.py` is doing a lot

It handles:

- Telegram routing
- conversation state
- wizard rendering
- validation
- admin checks
- flow control

For now this is acceptable, but as features grow, this file may become hard to maintain.

Possible future split:

- `bot.py`: Telegram app setup and handler registration
- `order_wizard.py`: order conversation logic
- `menus.py`: menu rendering
- `admin_handlers.py`: admin actions
- `user_handlers.py`: language/settings

### 2. Field names are still sheet-style in many layers

Examples:

- `Customer Name`
- `Payment Status`
- `Address/Note`

These are convenient for Google Sheets, but they leak into service and bot layers.

Supabase uses better column names:

- `customer_name`
- `payment_status`
- `address_note`

Architectural tradeoff: the app is currently using sheet-style field names as its internal domain model.

Long-term cleaner approach: create a proper `Order` domain object or normalized internal keys, then convert at the edges.

Example internal keys:

- `customer_name`
- `phone`
- `item`
- `quantity`
- `amount`
- `payment_status`

Then only Google Sheets exporter converts to sheet headers.

### 3. Conversation state is in Telegram context memory

`context.user_data` is temporary.

If the bot restarts while a user is halfway through an order, the draft order may be lost.

For this SME use case, that may be acceptable.

If the client later needs stronger reliability, draft orders could be stored in Supabase.

### 4. Google Sheets legacy backend still exists

This is useful for fallback, but there is a product decision to make:

- Keep Sheets as a supported primary backend?
- Or officially mark it legacy/export-only?

Since the current rule is Supabase source of truth, new features should be designed against Supabase first.

### 5. Callback validation needs tightening

The inline wizard callback path should validate that:

- confirm only works at preview step
- choice callbacks only work on choice steps
- required fields exist before saving

This is not a huge architecture problem, but it is important for data correctness.

## Mental Model for the Project

Think of the project in four layers:

### Layer 1: Interface

Files:

- `src/bot.py`
- `src/i18n.py`

Responsibility: talk to Telegram users.

### Layer 2: Application Services

Files:

- `src/services/orders.py`
- `src/services/admin.py`

Responsibility: business actions like create order, check admin, get reports.

### Layer 3: Storage Abstraction

Files:

- `src/storage.py`
- `src/storage_factory.py`
- `src/storage_mirror.py`

Responsibility: hide which backend is being used.

### Layer 4: External Adapters

Files:

- `src/storage_supabase.py`
- `src/storage_sheets.py`
- `src/sync_supabase_to_sheets.py`

Responsibility: talk to Supabase and Google Sheets.

## Short Architecture Diagram

```text
Telegram Bot User
    |
    v
src/bot.py
Telegram handlers, order wizard, menus
    |
    v
src/services/
OrderService, AdminService
    |
    v
src/storage.py
Storage protocol / contract
    |
    v
src/storage_factory.py
Chooses backend
    |
    +--> SupabaseStorage
    |       |
    |       v
    |    Supabase
    |
    +--> GoogleSheetsStorage
    |       |
    |       v
    |    Google Sheets as primary backend
    |
    +--> MirroredStorage
            |
            +--> primary: SupabaseStorage
            +--> mirror: GoogleSheetsExporter
```

## Recommended Architect Priorities

If onboarding as architect, the first priorities should be:

1. Make Supabase the explicit primary production path.
2. Keep Google Sheets only as export/mirror unless there is a specific client requiring Sheets primary.
3. Tighten wizard callback validation before live client use.
4. Split `bot.py` if it grows much more.
5. Introduce a cleaner internal order model if more order fields/features are added.
6. Add a clear deployment/config document explaining `.env`, Supabase schema, admin role setup, and optional Sheets export.

## One-Sentence Summary

This is a Telegram-first order management bot where `bot.py` handles the user conversation, services apply small business rules, storage adapters persist/query data, Supabase is the intended source of truth, and Google Sheets can either be legacy primary storage or an optional export mirror depending on configuration.
