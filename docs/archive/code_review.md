# Code Review — telegram-clothing-order-bot

Review of **performance**, **scalability**, and **user experience** across the full codebase.

---

## 🔴 Critical Issues

### 1. Google Sheets API called on every single interaction — no caching

Every time a user taps "📋 Unpaid List", "🚚 Pending Delivery", or "📊 Today Report", the bot calls:

```python
# storage_sheets.py L143-146
def read_orders(settings):
    ws = _worksheet(settings)        # → open_spreadsheet() → get_client() → authorize()
    rows = ws.get_all_records()      # Fetches ALL rows from the sheet
    return [...]
```

This chain means **every interaction**:
1. Creates new OAuth credentials from the service account file
2. Authorizes a new gspread client
3. Opens the spreadsheet by key
4. Fetches the entire worksheet
5. Filters in Python

With 500+ orders, each list/report request becomes **2–5 seconds** of blocking I/O.

> [!IMPORTANT]
> **Fix:** Cache the `gspread.Client` and `Spreadsheet` object in `GoogleSheetsStorage.__init__()` instead of re-creating them per call. Also cache `_worksheet()` and `_user_settings_ws()` results.

```python
class GoogleSheetsStorage:
    def __init__(self, settings):
        self.settings = settings
        self._client = get_client(settings)
        self._spreadsheet = self._client.open_by_key(settings.google_sheet_id)
        self._orders_ws = ensure_worksheet(self._spreadsheet, settings.google_sheet_tab)
        self._user_ws = ensure_worksheet(self._spreadsheet, USER_SETTINGS_TAB)
```

---

### 2. Race condition on order ID generation

```python
# storage_sheets.py L149-151
def next_order_id(settings):
    orders = read_orders(settings)       # Reads ALL orders
    return f"C-{len(orders) + 1:04d}"   # Count-based ID
```

If two users submit orders simultaneously, both calls may read the same count and generate the same `C-XXXX` ID. This is a **data integrity bug**.

> [!CAUTION]
> **Fix (Sheets):** Use `ws.row_count` or `len(ws.get_all_values())` which is atomic to the sheet, or add a timestamp suffix: `C-{count:04d}-{unix_ts}`.
>
> **Fix (Supabase):** Already handled — Supabase uses `order_code` generated via database sequence. ✅

---

### 3. `get_user_language()` does a full-table scan on every message

```python
# storage_sheets.py L211-218
def get_user_language(settings, telegram_user_id):
    ws = _user_settings_ws(settings)     # Opens spreadsheet again
    for row in ws.get_all_records():     # Downloads ALL user settings
        if str(row.get("Telegram User ID")) == user_id:
            ...
```

This runs on **every incoming message** via `get_lang()` (bot.py L86-95). With 100 users, that's 100 rows scanned + a full Sheets API roundtrip per message.

The in-memory cache in `context.user_data["lang"]` mitigates this for repeat messages in the same session, but **every bot restart** clears `user_data` and forces fresh lookups for all users.

> [!WARNING]
> **Fix:** For Sheets: build a local `{user_id: lang}` dict on startup and invalidate on `set_user_language()`. For Supabase: the indexed query is fine, but still benefits from an in-memory cache.

---

## 🟠 Performance Issues

### 4. `unpaid_orders()` and `pending_delivery_orders()` both call `read_orders()` independently

If an admin taps both lists, the bot downloads **the entire order sheet twice**. And `today_report()` does it a third time.

**Fix:** Add a time-based cache layer (e.g. `@functools.lru_cache` with TTL, or a simple dict with timestamp). A 30-second cache would eliminate redundant calls without stale data risk.

---

### 5. `_user_settings_ws()` re-validates headers on every call

```python
# storage_sheets.py L121-126
def _user_settings_ws(settings):
    spreadsheet = open_spreadsheet(settings)       # Full re-auth
    ws = ensure_worksheet(spreadsheet, USER_SETTINGS_TAB)
    if ws.row_values(1) != USER_SETTINGS_HEADERS:  # Extra API call
        ws.update("A1:E1", [USER_SETTINGS_HEADERS])
    return ws
```

The header check is an **extra API call on every language lookup**. Headers don't change at runtime.

**Fix:** Check headers once in `setup()` and trust them afterward.

---

### 6. `reply_text_safe()` retry doesn't back off

```python
# bot.py L79-83
except TimedOut:
    logger.warning("Telegram reply timed out; retrying once", exc_info=True)
    await message.reply_text(text, **kwargs)  # Immediate retry
```

An immediate retry on timeout may hit the same Telegram rate limit. Add a brief `asyncio.sleep(1)` before retrying.

---

## 🟡 Scalability Concerns

### 7. Google Sheets API quota: 100 requests per 100 seconds per user

Google's default Sheets API quota is **100 requests/100s**. With the current architecture, a single admin checking unpaid + pending + report uses ~9 API calls (3× auth + 3× open + 3× get_all_records). 

With **10-15 concurrent users**, the bot will start getting `429 Too Many Requests` errors from Google.

> [!WARNING]
> **Fix short-term:** Cache the client and worksheet objects (issue #1). This cuts API calls by ~60%.
> **Fix long-term:** Migrate to Supabase backend for any client exceeding ~50 orders/day.

---

### 8. Admin role check silently fails if `get_user_role` doesn't exist

```python
# services/admin.py L8-12
def is_admin_user(self, telegram_user_id):
    get_user_role = getattr(self.storage, "get_user_role", None)
    if not callable(get_user_role):
        return False                  # Sheets backend → everyone is non-admin
    return get_user_role(telegram_user_id) == "admin"
```

`GoogleSheetsStorage` doesn't implement `get_user_role()`, so **admin features are unreachable** for Sheets users. The `Storage` Protocol also doesn't declare it.

**Fix:** Either add `get_user_role()` to the `Storage` Protocol and implement it in both backends, or use an env-based admin list like `ADMIN_TELEGRAM_IDS`.

---

### 9. No pagination — list capped at 20 items with no "next page"

```python
# reports.py L110-113
for idx, row in enumerate(rows[:20], start=1):
    lines.append(order_line(row, idx))
if len(rows) > 20:
    lines.append(f"\nနောက်ထပ် {len(rows) - 20} ခု ရှိသေးပါတယ်။")
```

The overflow message is Burmese-only, even for English users. More importantly, **there's no way to see items beyond #20**.

**Fix:** Add inline keyboard pagination (page 1/2/3), or at minimum switch the overflow message to use `t(lang, ...)`.

---

### 10. No access control on admin-visible reports

Any user can tap "📋 Unpaid List", "🚚 Pending Delivery", and "📊 Today Report" — these are on the main menu for everyone. The `show_admin_panel` handler checks admin status, but the three report handlers don't.

For a clothing order bot handling financial data, this means **any user can see all unpaid amounts, customer names, and phone numbers**.

> [!CAUTION]
> **Fix:** Wrap `show_unpaid`, `show_pending`, and `show_report` with an admin check (or move them behind the admin panel).

---

## 🔵 User Experience Gaps

### 11. No input validation on freetext fields

The bot validates `Quantity` and `Amount` as numbers, but accepts any text for:
- **Phone** — no format check (could be "hello")
- **Customer Name** — no length limit
- **Item** — no length limit

A user could paste a 4000-character message as the "Item" field and it would be saved to the sheet.

**Fix:** Add basic length limits (e.g. max 100 chars per field) and a simple phone format check (`re.match(r'^[\d\s\-\+]+$', phone)`).

---

### 12. No way to view or edit existing orders after saving

Once an order is saved, users have no way to:
- View their past orders
- Mark an order as paid/delivered
- Cancel an existing order

Admins must manually edit the Google Sheet.

**Fix (Phase 2):** Add `/myorders` for users, and admin commands to update order status.

---

### 13. Payment status/method menus are English-only

```python
# bot.py L42-44
PAYMENT_STATUS_MENU = ReplyKeyboardMarkup([["Paid", "Unpaid"], ["COD", "Deposit"]], ...)
PAYMENT_METHOD_MENU = ReplyKeyboardMarkup([["KPay", "Wave"], ["AYA Pay", "CB Pay"], ["Cash", "Other"]], ...)
DELIVERY_STATUS_MENU = ReplyKeyboardMarkup([["Pending", "Delivered"], ["Pickup", "Cancelled"], ["Returned"]], ...)
```

Despite supporting Burmese, these menus are hardcoded in English. A Burmese user sees a mix of localized prompts and English buttons.

**Fix:** Add these labels to `i18n.py TEXT` and use `t(lang, ...)` to build the menus dynamically. The **stored values** can remain in English for consistency in the sheet.

---

### 14. `.env.example` has a duplicate `STORAGE_BACKEND` line

```
STORAGE_BACKEND=sheets     # Line 2
...
STORAGE_BACKEND=            # Line 11 — overwrites the first
```

Users copying this file will end up with an empty `STORAGE_BACKEND`, triggering the validation error.

**Fix:** Remove line 11, or comment it out with a note.

---

### 15. Supabase `today_report()` fetches `SELECT *` when only aggregates are needed

```python
# storage_supabase.py L103-106
res = self.client.table("orders") \
    .select("*") \
    .eq("order_date", today) \
    .execute()
```

Pulls every column for every order today, then aggregates in Python. 

**Fix:** Use `.select("amount, payment_status, delivery_status")` to fetch only needed columns, or better yet, create a Supabase database function for the aggregation.

---

## ✅ What's Done Well

| Area | Notes |
|------|-------|
| **Architecture** | Clean separation: bot → services → storage with Protocol-based backend swapping |
| **i18n** | Full English/Burmese support with centralized `TEXT` dict and `t()` helper |
| **ConversationHandler** | Proper state machine with 14 steps, cancel support, and edit-key flow |
| **Storage Protocol** | `Storage` Protocol enables Sheets ↔ Supabase swap without changing bot code |
| **Order preview + edit** | Users can review and fix individual fields before saving — excellent UX pattern |
| **Error resilience** | `reply_text_safe()` handles `TimedOut` with retry; `user_identity()` is null-safe |
| **Config validation** | `load_settings()` fails fast with clear error messages for missing env vars |
| **Report formatting** | `money()` formatter, bilingual report messages, order line formatting is clean |

---

## 📋 Priority Recommendations

| Priority | Issue | Effort |
|----------|-------|--------|
| 🔴 P0 | Cache gspread client & worksheet objects in `__init__` | 30 min |
| 🔴 P0 | Fix order ID race condition (add timestamp suffix) | 10 min |
| 🔴 P0 | Cache user language in-memory with invalidation | 20 min |
| 🔴 P0 | Fix `.env.example` duplicate `STORAGE_BACKEND` | 1 min |
| 🟠 P1 | Add admin check to report handlers (data leak) | 15 min |
| 🟠 P1 | Implement `get_user_role()` in Sheets backend | 30 min |
| 🟠 P1 | Cache `read_orders()` with short TTL to reduce API calls | 30 min |
| 🟡 P2 | Localize payment/delivery status menus to Burmese | 30 min |
| 🟡 P2 | Add input length limits and phone format check | 20 min |
| 🟡 P2 | Fix list overflow message to be bilingual | 5 min |
| 🟡 P2 | Add pagination to list views | 1-2 hrs |
| 🟡 P2 | Add `asyncio.sleep(1)` before timeout retry | 5 min |
| 🔵 P3 | Supabase: select only needed columns in `today_report()` | 10 min |
| 🔵 P3 | Remove header re-check from `_user_settings_ws()` | 5 min |
| 🔵 P3 | Add `/myorders` command for users to view past orders | 2-3 hrs |
