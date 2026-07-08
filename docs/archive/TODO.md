# TODO — Code Review Action Plan

## 🔴 P0 — Critical

- [ ] **P0-1: Cache gspread client in `__init__`** (30 min)
  - Edit `src/storage_sheets.py`: cache `gspread.Client`, `Spreadheet`, and both worksheets in `GoogleSheetsStorage.__init__()`
  - Remove redundant `get_client()` / `open_spreadsheet()` calls per request
  - Estimated impact: 60% fewer API calls, 2-3x faster responses

- [ ] **P0-2: Add admin check to report handlers** (15 min)
  - Edit `src/bot.py`: wrap `show_unpaid`, `show_pending`, `show_report` with `is_admin_user()` check
  - Non-admin users should get a friendly "admin only" message
  - Estimated impact: fixes data leak (customer names, phones, amounts)

- [ ] **P0-3: Fix order ID race condition** (10 min)
  - Edit `src/storage_sheets.py`: `next_order_id()` → add timestamp suffix
  - Change from `C-{len(orders)+1:04d}` to `C-{len(orders)+1:04d}-{unix_ts}`
  - Estimated impact: prevents duplicate IDs under concurrent orders

- [ ] **P0-4: Cache user language in-memory with invalidation** (20 min)
  - Edit `src/storage_sheets.py` (`GoogleSheetsStorage`): load `{user_id: lang}` dict on `setup()`, refresh on `set_user_language()`
  - Edit `src/bot.py` (`get_lang()`): check in-memory cache before hitting storage
  - Estimated impact: eliminates full-table scan per message

- [ ] **P0-5: Fix `.env.example` duplicate `STORAGE_BACKEND`** (1 min)
  - Edit `.env.example`: remove or comment out the duplicate line

---

## 🟠 P1 — High

- [ ] **P1-1: Localize payment/delivery status menus** (30 min)
  - Edit `src/i18n.py`: add `paid_btn`, `unpaid_btn`, `cod_btn`, `deposit_btn`, `kpay_btn`, `wave_btn`, etc. keys for both `en` and `my`
  - Edit `src/bot.py`: build `PAYMENT_STATUS_MENU`, `PAYMENT_METHOD_MENU`, `DELIVERY_STATUS_MENU` dynamically with `t(lang, ...)`
  - Stored values remain English for sheet consistency

- [ ] **P1-2: Add input length and phone validation** (20 min)
  - Edit `src/bot.py`: add validation helpers
  - Phone: `re.match(r'^[\d\s\-\+]+$', phone)` 
  - Name/Item: max 100 chars
  - Show localized error messages

- [ ] **P1-3: Add short TTL cache to `read_orders()`** (30 min)
  - Edit `src/storage_sheets.py`: simple dict + timestamp cache with 30-second TTL
  - Invalidate on `append_order()` 
  - Prevents redundant full-sheet fetches when admin checks multiple lists

---

## 🟡 P2 — Medium

- [ ] **P2-1: Fix list overflow message to be bilingual** (5 min)
  - Edit `src/reports.py`: replace hardcoded Burmese with `t(lang, "more_items", count=...)`

- [ ] **P2-2: Add pagination to list views** (1-2 hrs)
  - Edit `src/reports.py` + `src/bot.py`: inline keyboard with page navigation
  - Show 10 items per page, "◀️ Prev" / "Next ▶️" buttons

- [ ] **P2-3: Supabase `select()` optimization for `today_report()`** (10 min)
  - Edit `src/storage_supabase.py`: `.select("amount, payment_status, delivery_status, order_date")` instead of `.select("*")`

- [ ] **P2-4: Add `asyncio.sleep(1)` before timeout retry** (5 min)
  - Edit `src/bot.py`: `reply_text_safe()` → `await asyncio.sleep(1)` before second attempt

- [ ] **P2-5: Remove header re-check from `_user_settings_ws()`** (5 min)
  - Edit `src/storage_sheets.py`: check headers once in `setup()`, trust afterward

---

## 🔵 P3 — Low / Future

- [ ] **P3-1: Add `get_user_role()` to Storage Protocol + both backends** (30 min)
  - Add to `Storage` Protocol in `src/storage.py`
  - Implement in `GoogleSheetsStorage` (env-based `ADMIN_TELEGRAM_IDS` list)
  - Implement in `SupabaseStorage` (DB lookup)
  - Enables admin panel for Sheets users

- [ ] **P3-2: Add `/myorders` command for users to view past orders** (2-3 hrs)
  - New conversation state or simple command
  - Filter orders by phone number match

---

## Done

_None yet._
