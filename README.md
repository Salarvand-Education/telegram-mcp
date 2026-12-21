# telegram-mcp

سرور MCP تلگرام برای **حساب شخصی** (نه فقط ربات)، ساخته‌شده با [Telethon](https://docs.telethon.dev/) و SDK رسمی پایتون MCP (`mcp`).

این سرور به عنوان یک MCP server روی **stdio** (پیش‌فرض) یا **Streamable HTTP** (اختیاری) اجرا می‌شود و ۱۰۴ ابزار برای خواندن و مدیریت چت‌ها، پیام‌ها، فایل‌ها، گروه‌ها، کانال‌ها، تاپیک‌ها، استوری‌ها، مخاطبین، پوشه‌ها، نشست‌های امنیتی، استیکرها، نظرسنجی‌ها، ری‌اکشن‌ها و وضعیت آنلاین در اختیار ایجنت می‌گذارد.

> ⚠️ این ابزار با حساب واقعی شما کار می‌کند. ارسال پیام، حذف پیام، خروج از گروه و خروج از حساب، اقدام‌های واقعی هستند. نشست تلگرام و فایل `.env` را مثل رمز عبور محافظت کنید و هرگز آن‌ها را commit نکنید.

---

## فهرست

- [امکانات](#امکانات)
- [پیش‌نیازها](#پیشنیازها)
- [گرفتن api_id و api_hash](#گرفتن-api_id-و-api_hash)
- [نصب](#نصب)
- [تنظیمات محیطی](#تنظیمات-محیطی)
- [لاگین اولیه](#لاگین-اولیه)
- [اجرا و اتصال به کلاینت‌ها](#اجرا-و-اتصال-به-کلاینتها)
- [قرارداد خروجی و نکات پارامترها](#قرارداد-خروجی-و-نکات-پارامترها)
- [مثال هر ۱۰۴ ابزار](#مثال-هر-۱۰۴-ابزار)
- [ساختار پروژه](#ساختار-پروژه)
- [تست‌ها](#تستها)
- [امنیت](#امنیت)
- [رفع اشکال](#رفع-اشکال)

---

## امکانات

- **اتصال با حساب کاربر:** `api_id` و `api_hash` از محیط، نشست ذخیره‌شده تا فقط بار اول لاگین لازم باشد، کد تایید در ترمینال یا فایل، پشتیبانی از رمز تایید دو مرحله‌ای (2FA).
- **چت‌ها:** لیست خصوصی/گروه/سوپرگروه/کانال، آرشیو، پین‌شده، خوانده‌نشده، پوشه، جستجوی چت، جستجوی کاربر، اطلاعات کامل چت.
- **پیام‌ها:** خواندن با صفحه‌بندی، فیلتر تاریخ، فرستنده، جستجو، ریپلای، فوروارد، وضعیت خوانده‌شدن، تاریخ خوانده‌شدن پیام خروجی، پیام‌های سنجاق‌شده، جستجوی سراسری، کپی پیام، فوروارد گروهی از چند چت، لینک پیام، لیست کاربرانی که پیام را دیده‌اند، مدیریت درفت‌ها و پیام‌های زمان‌بندی‌شده.
- **ارسال:** متن، ریپلای، فوروارد، ویرایش، حذف، پین، تیک خواندن، ارسال زمان‌بندی‌شده (با تغییر زمان یا حذف پیام زمان‌بندی‌شده)، دکمه شیشه‌ای، کلیک روی دکمه شیشه‌ای پیام‌ها (callback).
- **رسانه:** ارسال فایل، عکس، ویس، ویدیو، آهنگ با metadata، آلبوم ۲ تا ۱۰ عکسه، گیف محلی، استیکر، لوکیشن و کارت مخاطب با کپشن و ریپلای، دانلود رسانه با انتخاب نوع.
- **تاپیک‌ها و انجمن‌ها:** لیست تاپیک‌های سوپرگروه، ساخت و ویرایش تاپیک (عنوان، آیکون، بستن، مخفی‌کردن) و ارسال پیام در تاپیک.
- **استوری‌ها و نزدیک‌ها:** خواندن استوری مخاطبین و یک کاربر، خوانده‌شده کردن، مخفی‌کردن، دانلود استوری، پست کردن استوری جدید و لیست کاربران نزدیک آنلاین.
- **مخاطبین:** لیست و جستجوی مخاطبین، افزودن با شناسه یا شماره تلفن، حذف، بلاک و آنبلاک، لیست بلاک‌شده‌ها و لیست حساب‌های حذف‌شده موجود در گفتگوها.
- **حساب و امنیت:** اطلاعات کامل حساب، لیست نشست‌های فعال، خروج از یک نشست یا همه نشست‌های دیگر، تغییر نام و بیوگرافی، پست کردن استوری.
- **پوشه‌ها:** لیست پوشه‌های چت، لیست گفتگوهای پوشه، آخرین پیام‌های پوشه، خارج کردن خوانای چت از آرشیو (`unarchive_chat`).
- **پایداری:** پشتیبانی از پروکسی SOCKS5، انتظار خودکار Telethon برای FloodWait (قابل تنظیم با `TELEGRAM_FLOOD_SLEEP_THRESHOLD`)، پیام فارسی برای خطاهای FloodWait و صفحه‌بندی یکدست (`has_more` و `next_offset`/`next_offset_id`) در ابزارهای لیستی.
- **گروه و کانال:** ساخت گروه/کانال/سوپرگروه، افزودن و حذف عضو، ادمین و عادی‌کردن، لیست و جستجوی اعضا، ترک کردن، جوین با لینک دعوت یا لینک عمومی.
- **کاربران:** جستجوی سراسری، اطلاعات کامل کاربر (بیوگرافی، وضعیت آنلاین، چت‌های مشترک).
- **Saved Messages:** ارسال یادداشت، خواندن، بوکمارک‌کردن پیام‌ها.
- **استیکر، گیف، ایموجی:** لیست استیکرست‌ها و استیکرها، ارسال استیکر، لیست و ارسال گیف ذخیره‌شده، لیست ایموجی‌های دسته‌بندی‌شده، ارسال ایموجی.
- **تعامل:** نظرسنجی (عادی، چندجوابی، آزمونی)، رأی‌دادن، ری‌اکشن، لیست ری‌اکشن‌های مجاز، خواندن دکمه‌ها و ری‌اکشن‌های پیام.
- **وضعیت:** آنلاین/آفلاین، «در حال تایپ» و اکشن‌های دیگر.
- **کانال:** خواندن کانال به صورت خوراک (Feed) و علامت‌گذاری خوانده‌شده.
- **خروجی و خطای یکدست:** همه ابزارها JSON تمیز برمی‌گردانند و خطاها پیام فارسی با `code` ماشینی و `hint` راهنما دارند.

---

## پیش‌نیازها

- Python **3.11** یا بالاتر (توسعه و تست با Python 3.12 انجام شده است).
- یک حساب شخصی تلگرام.
- دسترسی به `my.telegram.org` برای گرفتن `api_id` و `api_hash`.
- `mcp>=2.4,<3`، `telethon>=1.46,<2` و `python-socks` (برای پروکسی SOCKS5)؛ همه با `pip install` نصب می‌شوند.

---

## گرفتن api_id و api_hash

1. به <https://my.telegram.org> بروید و با شماره تلفن حساب تلگرام خود وارد شوید. کد تایید در تلگرام شما می‌آید.
2. روی **API development tools** کلیک کنید.
3. فرم را پر کنید:
   - **App title:** مثلاً `Telegram MCP`
   - **Short name:** مثلاً `telegrammcp`
   - **URL:** اختیاری
   - **Platform:** مثلاً `Other` یا `Desktop`
   - **Description:** اختیاری
4. روی **Create application** بزنید.
5. مقادیر **App api_id** (عدد) و **App api_hash** (رشته) را کپی کنید و در فایل `.env` بگذارید.

این دو مقدار را در چت، ایمیل، اسکرین‌شات یا مخزن گیت قرار ندهید. اگر لو رفتند، از همان صفحه دکمه **Reset** یا حذف اپ را بزنید.

---

## نصب

```bash
git clone https://github.com/Salarvand-Education/telegram-mcp.git
cd telegram-mcp

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -e ".[dev]"            # فقط اجرا: pip install -e .
cp .env.example .env
```

بعد فایل `.env` را باز کنید و مقادیر واقعی را بگذارید.

برای بررسی نصب:

```bash
telegram-mcp --version
telegram-mcp --help
```

---

## تنظیمات محیطی

هیچ credential واقعی در کد نیست. همه چیز از متغیرهای محیطی یا فایل `.env` در پوشه جاری خوانده می‌شود.

| متغیر | الزامی | پیش‌فرض | توضیح |
|---|---|---|---|
| `TELEGRAM_API_ID` | بله | — | عدد `api_id` از my.telegram.org |
| `TELEGRAM_API_HASH` | بله | — | رشته `api_hash` از my.telegram.org |
| `TELEGRAM_SESSION_PATH` | خیر | `.telegram_session` | مسیر نشست. Telethon پسوند `.session` را اضافه می‌کند؛ مثلاً `.telegram_session.session` |
| `TELEGRAM_PHONE` | خیر | — | شماره با پیش‌شماره کشور، مثل `+989120000000`؛ برای لاگین راحت‌تر |
| `TELEGRAM_CODE_FILE` | خیر | `.telegram_code` | فایلی که کد تایید از آن خوانده می‌شود (برای لاگین بدون ترمینال) |
| `TELEGRAM_PASSWORD_FILE` | خیر | `.telegram_password` | فایل رمز 2FA |
| `TELEGRAM_PASSWORD` | خیر | — | رمز 2FA در محیط (فایل امن‌تر است) |
| `TELEGRAM_DOWNLOAD_DIR` | خیر | `downloads` | پوشه مقصد `download_media` و `download_story` |
| `TELEGRAM_LOG_LEVEL` | خیر | `INFO` | `DEBUG`، `INFO`، `WARNING`، `ERROR` |
| `TELEGRAM_HTTP_HOST` | خیر | `127.0.0.1` | آدرس گوش‌دادن HTTP |
| `TELEGRAM_HTTP_PORT` | خیر | `8765` | پورت HTTP |
| `TELEGRAM_HTTP_PATH` | خیر | `/mcp` | مسیر endpoint در HTTP |
| `TELEGRAM_TRANSPORT` | خیر | `stdio` | انتقال پیش‌فرض در `serve` |
| `TELEGRAM_PROXY_URL` | خیر | — | آدرس کامل پروکسی SOCKS5؛ نمونه: `socks5://user:pass@127.0.0.1:1080` |
| `TELEGRAM_PROXY_HOST` | خیر | — | آدرس پروکسی SOCKS5 (جایگزین `TELEGRAM_PROXY_URL`) |
| `TELEGRAM_PROXY_PORT` | خیر | — | پورت پروکسی (اگر `TELEGRAM_PROXY_HOST` بدهید لازم است) |
| `TELEGRAM_PROXY_TYPE` | خیر | `socks5` | فقط `socks5` پشتیبانی می‌شود |
| `TELEGRAM_PROXY_USERNAME` / `TELEGRAM_PROXY_PASSWORD` | خیر | — | احراز هویت پروکسی در صورت نیاز |
| `TELEGRAM_PROXY_RDNS` | خیر | `true` | حل DNS از طریق پروکسی |
| `TELEGRAM_FLOOD_SLEEP_THRESHOLD` | خیر | `60` | Telethon برای FloodWait تا این تعداد ثانیه خودکار صبر می‌کند؛ `0` یعنی فوراً خطای `FLOOD_WAIT` برگردد |

فایل `.env`، همه فایل‌های `*.session`، `.telegram_code` و `.telegram_password` در `.gitignore` هستند.

---

## لاگین اولیه

فقط **بار اول** (یا بعد از `logout` / باطل‌شدن نشست) لاگین لازم است. بعد از آن، نشست در فایل `TELEGRAM_SESSION_PATH` ذخیره می‌شود و سرور بدون پرسیدن کد وصل می‌شود.

### روش ۱: لاگین تعاملی در ترمینال (پیشنهادی)

```bash
source .venv/bin/activate
telegram-mcp login
```

- شماره تلفن را می‌پرسد (یا از `TELEGRAM_PHONE` می‌خواند).
- کد تایید را در ترمینال می‌پرسد. کد در تلگرام شما می‌آید.
- اگر 2FA فعال باشد، رمز را مخفیانه (`getpass`) می‌پرسد.
- بعد از موفقیت، نشست ذخیره می‌شود. خروجی JSON با `ok: true` و اطلاعات کاربر است.

وضعیت و خروج:

```bash
telegram-mcp status     # authorized=true/false بدون نمایش رمز یا hash
telegram-mcp logout     # باطل‌کردن نشست روی سرور تلگرام و پاک‌کردن اتصال
```

### روش ۲: کد از فایل (برای محیط بدون ترمینال تعاملی)

1. در `.env` بگذارید: `TELEGRAM_CODE_FILE=.telegram_code` (یا مسیر دلخواه).
2. یک بار تلگرام کد را می‌فرستد. می‌توانید با ابزار MCP `telegram_login` بدون فیلد `code` صدا بزنید تا کد ارسال شود؛ پاسخ `AUTH_CODE_REQUIRED` می‌دهد و مسیر فایل را نشان می‌دهد.
3. کد را در فایل بگذارید:

   ```bash
   printf '12345' > .telegram_code
   chmod 600 .telegram_code
   ```

4. دوباره `telegram_login` را صدا بزنید یا `telegram-mcp login` را اجرا کنید. کد از فایل خوانده می‌شود.
5. بعد از لاگین موفق، فایل کد را پاک کنید: `rm -f .telegram_code`.

برای 2FA یا `TELEGRAM_PASSWORD_FILE=.telegram_password` بسازید (مثلاً `printf 'my-2fa-password' > .telegram_password && chmod 600 .telegram_password`) یا `TELEGRAM_PASSWORD` را در محیط بگذارید. بعد از لاگین موفق فایل رمز را پاک کنید.

### روش ۳: از داخل ایجنت MCP

1. `telegram_status` را صدا بزنید. اگر `authorized=false` بود:
2. `telegram_login` را بدون `code` صدا بزنید تا کد ارسال شود (پاسخ `AUTH_CODE_REQUIRED`).
3. کد را در فیلد `code` بفرستید یا در `TELEGRAM_CODE_FILE` بگذارید و دوباره `telegram_login` را صدا بزنید.
4. اگر 2FA فعال باشد، پاسخ `AUTH_2FA_REQUIRED` می‌دهد؛ `password` را بفرستید یا فایل رمز را بگذارید و دوباره تلاش کنید.

> کد و رمز 2FA را در چت‌های طولانی‌مدت یا لاگ ایجنت قرار ندهید. روش ترمینال یا فایل امن‌تر است.

---

## اجرا و اتصال به کلاینت‌ها

### اجرای دستی

```bash
telegram-mcp                         # stdio (پیش‌فرض) — مناسب کلاینت‌های MCP
telegram-mcp serve                   # همان stdio
telegram-mcp serve --transport streamable-http --host 127.0.0.1 --port 8765 --path /mcp
```

در حالت stdio، سرور روی stdin/stdout صحبت می‌کند و **هیچ چیزی روی stdout چاپ نمی‌کند**؛ لاگ‌ها به stderr می‌روند.

### Claude Code

فایل `.mcp.json` در ریشه پروژه (یا در پوشه‌ای که Claude Code را اجرا می‌کنید):

```json
{
  "mcpServers": {
    "telegram": {
      "command": "/ABS/PATH/telegram-mcp/.venv/bin/telegram-mcp",
      "args": [],
      "env": {
        "TELEGRAM_API_ID": "1234567",
        "TELEGRAM_API_HASH": "your_api_hash_here",
        "TELEGRAM_SESSION_PATH": "/ABS/PATH/telegram-mcp/.telegram_session",
        "TELEGRAM_DOWNLOAD_DIR": "/ABS/PATH/telegram-mcp/downloads"
      }
    }
  }
}
```

یا با CLI خود Claude Code:

```bash
claude mcp add --scope user telegram \
  --env TELEGRAM_API_ID=1234567 \
  --env TELEGRAM_API_HASH=your_api_hash_here \
  --env TELEGRAM_SESSION_PATH=/ABS/PATH/telegram-mcp/.telegram_session \
  -- /ABS/PATH/telegram-mcp/.venv/bin/telegram-mcp
```

سپس داخل Claude Code با `/mcp` اتصال `telegram` را بررسی کنید. اگر credential‌ها از قبل در محیط شل شما هستند، می‌توانید فقط دستور اجرا را بدهید. اگر `.mcp.json` را در گیت commit می‌کنید، credential‌ها را داخلش نگذارید.

روی Windows مسیر اجرایی چیزی شبیه `C:\path\to\telegram-mcp\.venv\Scripts\telegram-mcp.exe` است.

### Claude Desktop

فایل تنظیمات را باز کنید:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

و بلوک `mcpServers` بالا را با مسیرهای مطلق خودتان داخل آن بگذارید. سپس Claude Desktop را کامل ببندید و دوباره باز کنید.

### Cursor / VS Code / کلاینت‌های سازگار با MCP

- **Cursor:** فایل `.cursor/mcp.json` (پروژه) یا تنظیمات MCP سراسری؛ همان ساختار `mcpServers` بالا.
- **VS Code:** فایل `.vscode/mcp.json` با کلید `servers` (نام سرور → `type: "stdio"`, `command`, `args`, `env`).
- هر کلاینتی که MCP stdio را پشتیبانی می‌کند: `command` را مسیر مطلق فایل اجرایی `telegram-mcp` و `args` را خالی بگذارید و متغیرهای محیطی را در بخش `env` بدهید.

اگر کلاینت شما محیط را از شل به ارث نمی‌برد، حتماً `env` را در تنظیمات کلاینت بگذارید. سرور `.env` را از **پوشه جاری** می‌خواند، نه از پوشه نصب پکیج.

### انتقال HTTP (اختیاری)

```bash
telegram-mcp serve --transport streamable-http --host 127.0.0.1 --port 8765 --path /mcp
```

- آدرس endpoint: `http://127.0.0.1:8765/mcp`
- در کلاینت‌هایی که MCP Streamable HTTP دارند، این URL را به عنوان MCP server وارد کنید.
- برای تست سریع می‌توانید از MCP Inspector یا `npx mcp-remote http://127.0.0.1:8765/mcp` استفاده کنید.

> ⚠️ سرور HTTP احراز هویت داخلی ندارد و با نشست تلگرام شما کار می‌کند. فقط روی `127.0.0.1` یا شبکه امن اجرا کنید. برای دسترسی از راه دور، آن را پشت reverse proxy با TLS و احراز هویت (مثل Basic Auth یا توکن) بگذارید. قبل از اجرای HTTP، یک بار لاگین را در ترمینال انجام دهید.

---

## قرارداد خروجی و نکات پارامترها

همه ابزارها یک رشته JSON برمی‌گردانند:

**موفق:**

```json
{"ok": true, "data": { ... }}
```

**خطا (پیام فارسی):**

```json
{
  "ok": false,
  "error": {
    "code": "CHAT_NOT_FOUND",
    "message": "چت یا کاربر پیدا نشد: @unknown.",
    "hint": "آیدی عددی، @username یا لینک معتبر بفرستید..."
  }
}
```

- `code` انگلیسی و ماشینی است؛ `message` و `hint` فارسی‌اند.
- خطاهای Telethon (مثل `FloodWaitError`، `ChatAdminRequiredError`، `ChannelPrivateError`، `SessionPasswordNeededError` و...) به کد و پیام فارسی ترجمه می‌شوند. جزئیات خام سرور تلگرام و credentialها در پاسخ خطا یا لاگ قرار نمی‌گیرند.
- **ارجاع به چت (`chat`):** آیدی عددی (مثل `-1001234567890` یا `123456789`)، `@username`، لینک `t.me/username` یا `"me"` برای Saved Messages. برای اطمینان، اول `list_chats` یا `search_chats` را صدا بزنید.
- **صفحه‌بندی پیام‌ها:** خروجی `next_offset_id` و `has_more` دارد. برای صفحه بعد همان `next_offset_id` را به `offset_id` بدهید.
- **تاریخ‌ها:** ISO-8601 با منطقه زمانی؛ نمونه `2026-12-21T09:30:00+03:30`. اگر منطقه زمانی ندهید، UTC فرض می‌شود. `schedule_date` باید در آینده باشد.
- **وضعیت خوانده‌شدن:** برای پیام‌های ورودی `is_read=true` است. تلگرام وضعیت خوانده‌شدن را برای هر پیام خروجی جدا ذخیره نمی‌کند؛ برای پیام‌های خروجی `is_read` ممکن است `null` باشد. برای تاریخ دقیق خوانده‌شدن پیام خروجی از `get_outbox_read_date` استفاده کنید. برای علامت‌زدن کل چت از `mark_read` استفاده کنید.
- **شماره گزینه‌ها در نظرسنجی از صفر است:** گزینه اول `0`، دومی `1` و...
- **استیکر و گیف:** مقدار `access_hash` و شناسه‌ها را به صورت **رشته** از خروجی لیست کپی کنید (ممکن است بزرگ‌تر از محدوده امن عدد در JavaScript باشند). `file_reference` هم Base64 است.
- **ارسال زمان‌بندی‌شده:** در `send_message`، `reply_to_message`، `send_buttons`، `send_file`، `send_photo`، `send_voice`، `send_video`، `forward_messages`، `send_to_saved`، `bookmark_messages`، `send_sticker`، `send_gif`، `send_emojis` و `create_poll` پارامتر `schedule_date` وجود دارد.
- **فایل‌ها:** `send_file`، `send_photo`، `send_voice` و `send_video` فایل را از روی همان ماشینی می‌خوانند که سرور MCP اجرا می‌شود. `download_media` فقط داخل `TELEGRAM_DOWNLOAD_DIR` ذخیره می‌کند و نام فایل نباید شامل `/` یا `\` باشد.
- **ساختار `buttons`:** آرایه‌ای از ردیف‌هاست؛ هر دکمه `text` و دقیقاً یکی از `url` یا `data` دارد:

  ```json
  [
    [{"text": "وب‌سایت", "url": "https://example.com"}],
    [{"text": "تایید", "data": "yes"}, {"text": "رد", "data": "no"}]
  ]
  ```

---

## مثال هر ۱۰۴ ابزار

پارامترهای اختیاری که در مثال نیامده‌اند، مقدار پیش‌فرض دارند. همه مثال‌ها را می‌توان به عنوان `arguments` در `tools/call` فرستاد.

### حساب (۴ ابزار)

| ابزار | کار | مثال |
|---|---|---|
| `telegram_status` | وضعیت اتصال و ورود، بدون افشای رمز | `{}` |
| `telegram_login` | ورود با شماره، کد و در صورت نیاز رمز 2FA | `{"phone": "+989120000000", "code": "12345"}` |
| `telegram_logout` | خروج و باطل‌کردن نشست | `{}` |
| `get_me` | اطلاعات حساب فعلی | `{}` |

### چت‌ها و کاربران (۸ ابزار)

| ابزار | کار | مثال |
|---|---|---|
| `list_chats` | لیست چت‌ها با فیلتر نوع/آرشیو/پین/خوانده‌نشده | `{"chat_type": "channel", "archived": false, "limit": 10}` |
| `search_chats` | جستجو در نام و username چت‌ها | `{"query": "news", "limit": 10}` |
| `get_chat_info` | اطلاعات کامل چت/گروه/کانال/کاربر | `{"chat": "@username"}` |
| `archive_chat` | آرشیو یا خروج از آرشیو | `{"chat": -1001234567890, "archived": true}` |
| `pin_chat` | پین یا برداشتن پین گفتگو | `{"chat": "@username", "pinned": true}` |
| `mark_chat_unread` | علامت خوانده‌نشده یا برداشتن آن | `{"chat": "@username", "unread": true}` |
| `search_users` | جستجوی کاربران تلگرام | `{"query": "Sara", "limit": 10}` |
| `get_user_info` | پروفایل کامل کاربر | `{"user": "@username"}` |

### پیام‌ها (۱۲ ابزار)

| ابزار | کار | مثال |
|---|---|---|
| `list_messages` | خواندن پیام‌ها با صفحه‌بندی/تاریخ/جستجو | `{"chat": "@username", "limit": 20, "offset_id": 0, "min_date": "2026-12-01T00:00:00+03:30"}` |
| `get_message` | خواندن یک پیام کامل | `{"chat": "@username", "message_id": 42}` |
| `get_outbox_read_date` | تاریخ خوانده‌شدن پیام خروجی | `{"chat": "@username", "message_id": 42}` |
| `send_message` | ارسال متن، ریپلای، زمان‌بندی | `{"chat": "@username", "text": "سلام", "reply_to": 42, "schedule_date": "2026-12-21T09:00:00+03:30"}` |
| `reply_to_message` | پاسخ (ریپلای) به یک پیام | `{"chat": "@username", "message_id": 42, "text": "ممنون"}` |
| `send_buttons` | ارسال متن با دکمه شیشه‌ای | `{"chat": "@username", "text": "انتخاب کنید", "buttons": [[{"text": "سایت", "url": "https://example.com"}], [{"text": "تایید", "data": "yes"}]]}` |
| `edit_message` | ویرایش پیام ارسالی خودتان | `{"chat": "@username", "message_id": 42, "text": "متن ویرایش‌شده"}` |
| `delete_messages` | حذف یک یا چند پیام | `{"chat": "@username", "message_ids": [42, 43], "revoke": true}` |
| `forward_messages` | فوروارد پیام‌ها به چت دیگر | `{"from_chat": "@source", "message_ids": [42], "to_chat": "@target"}` |
| `pin_message` | پین یا برداشتن پین پیام | `{"chat": "@username", "message_id": 42, "notify": false, "unpin": false}` |
| `mark_read` | تیک خواندن تا یک پیام یا کل چت | `{"chat": "@username", "message_id": 50}` |
| `get_message_buttons` | خواندن دکمه‌های یک پیام | `{"chat": "@username", "message_id": 42}` |

### رسانه (۵ ابزار)

| ابزار | کار | مثال |
|---|---|---|
| `send_file` | ارسال فایل/سند/گیف محلی با کپشن | `{"chat": "@username", "file_path": "/home/user/report.pdf", "caption": "گزارش", "force_document": true}` |
| `send_photo` | ارسال عکس | `{"chat": "@username", "file_path": "/home/user/photo.jpg", "caption": "عکس"}` |
| `send_voice` | ارسال ویس (OGG/Opus) | `{"chat": "@username", "file_path": "/home/user/voice.ogg"}` |
| `send_video` | ارسال ویدیو یا ویدیو مسیج | `{"chat": "@username", "file_path": "/home/user/clip.mp4", "caption": "کلیپ", "video_note": false}` |
| `download_media` | ذخیره رسانه پیام در پوشه دانلود | `{"chat": "@username", "message_id": 42, "filename": "photo.jpg"}` |

### گروه، کانال، Saved Messages و خوراک (۱۵ ابزار)

| ابزار | کار | مثال |
|---|---|---|
| `create_group` | ساخت گروه معمولی | `{"title": "تیم پروژه", "user_ids": ["@ali", "@sara"]}` |
| `create_channel` | ساخت کانال پخش یا سوپرگروه | `{"title": "اخبار پروژه", "about": "اطلاعیه‌ها", "megagroup": false, "username": "project_news"}` |
| `add_members` | افزودن کاربر به گروه/کانال | `{"chat": "@project_news", "user_ids": ["@ali", "@sara"]}` |
| `remove_member` | حذف (اخراج) عضو | `{"chat": "@project_news", "user_id": "@ali"}` |
| `promote_member` | ادمین‌کردن عضو با دسترسی‌های دلخواه | `{"chat": "@project_news", "user_id": "@sara", "rank": "Editor", "pin_messages": true}` |
| `demote_member` | برگرداندن ادمین به عضو عادی | `{"chat": "@project_news", "user_id": "@sara"}` |
| `leave_chat` | ترک گروه/سوپرگروه/کانال | `{"chat": "@project_news"}` |
| `join_chat` | جوین با لینک دعوت یا لینک عمومی | `{"invite_link": "https://t.me/+AbCdEfGh12"}` |
| `list_members` | لیست اعضا یا فقط ادمین‌ها | `{"chat": "@project_news", "limit": 50, "only_admins": false}` |
| `search_members` | جستجوی عضو | `{"chat": "@project_news", "query": "sara", "limit": 20}` |
| `send_to_saved` | نوشتن یادداشت در Saved Messages | `{"text": "یادآوری: جلسه فردا ساعت ۱۰"}` |
| `get_saved_messages` | خواندن Saved Messages با جستجو | `{"limit": 20, "offset_id": 0, "search": "جلسه"}` |
| `bookmark_messages` | فوروارد پیام‌ها به Saved Messages | `{"chat": "@project_news", "message_ids": [42, 43]}` |
| `get_channel_feed` | خواندن خوراک کانال پخش | `{"channel": "@project_news", "limit": 20, "max_date": "2026-12-20T23:59:59+03:30"}` |
| `mark_channel_read` | خوانده‌شدن پست‌های کانال | `{"channel": "@project_news", "message_id": 100}` |

### استیکر، گیف، ایموجی و ری‌اکشن‌های مجاز (۸ ابزار)

| ابزار | کار | مثال |
|---|---|---|
| `list_sticker_sets` | لیست استیکرست‌های نصب‌شده | `{"limit": 50}` |
| `list_stickers` | لیست استیکرهای یک ست | `{"set_name": "cats", "limit": 50, "offset": 0}` |
| `send_sticker` | ارسال استیکر با شناسه‌های گرفته‌شده | `{"chat": "@username", "sticker_id": "5123456789", "access_hash": "1234567890123456789", "file_reference": "Base64..."}` |
| `list_saved_gifs` | لیست گیف‌های ذخیره‌شده | `{"limit": 50}` |
| `send_gif` | ارسال گیف ذخیره‌شده | `{"chat": "@username", "document_id": "5123456789", "access_hash": "1234567890123456789", "file_reference": "Base64...", "caption": "😂"}` |
| `list_emojis` | لیست ایموجی‌ها بر اساس دسته | `{"category": "smileys"}` |
| `send_emojis` | ارسال ایموجی با تکرار | `{"chat": "@username", "emoji": "🔥", "repeat": 3}` |
| `list_available_reactions` | لیست ری‌اکشن‌های مجاز تلگرام | `{"limit": 100}` |

### نظرسنجی، ری‌اکشن و وضعیت (۶ ابزار)

| ابزار | کار | مثال |
|---|---|---|
| `create_poll` | ساخت نظرسنجی عادی/چندجوابی/آزمونی | `{"chat": "@username", "question": "ناهار چی؟", "options": ["پیتزا", "ساندویچ"], "is_anonymous": true, "quiz_mode": false}` |
| `vote_poll` | رأی‌دادن به نظرسنجی (شماره از صفر) | `{"chat": "@username", "message_id": 42, "options": [0]}` |
| `react_to_message` | زدن یا برداشتن ری‌اکشن | `{"chat": "@username", "message_id": 42, "emoji": "👍", "big": false}` |
| `get_reactions` | خواندن ری‌اکشن‌های پیام | `{"chat": "@username", "message_id": 42}` |
| `set_online` | آنلاین یا آفلاین کردن حساب | `{"online": true}` |
| `send_typing` | نمایش «در حال تایپ» یا اکشن دیگر | `{"chat": "@username", "action": "typing"}` |

### پیام‌های کامل‌تر و کالبک (۱۴ ابزار جدید)

| ابزار | کار | مثال |
|---|---|---|
| `get_pinned_messages` | لیست پیام‌های سنجاق‌شده چت | `{"chat": "@username", "limit": 20, "offset_id": 0}` |
| `search_global_messages` | جستجوی سراسری پیام در همه چت‌ها | `{"query": "قرار", "limit": 20, "offset_rate": 0, "offset_id": 0}` |
| `get_message_read_participants` | کاربرانی که پیام را دیده‌اند | `{"chat": "@channel", "message_id": 42, "limit": 50, "offset": 0}` |
| `get_message_link` | ساخت لینک پیام | `{"chat": "@channel", "message_id": 42}` |
| `copy_message` | کپی پیام به چت دیگر بدون برچسب فوروارد | `{"from_chat": "@source", "message_id": 42, "to_chat": "@dest", "caption": "متن جدید"}` |
| `forward_messages_bulk` | فوروارد گروهی از چند چت | `{"to_chat": "me", "items": [{"from_chat": "@a", "message_ids": [1, 2]}, {"from_chat": "@b", "message_ids": [9]}]}` |
| `list_drafts` | لیست درفت‌ها | `{"limit": 20, "offset": 0}` |
| `save_draft` | ذخیره یا تغییر درفت چت | `{"chat": "@username", "text": "پیش‌نویس", "reply_to": 5, "link_preview": true}` |
| `clear_draft` | پاک کردن درفت یک چت | `{"chat": "@username"}` |
| `clear_all_drafts` | پاک کردن همه درفت‌ها | `{}` |
| `list_scheduled_messages` | لیست پیام‌های زمان‌بندی‌شده | `{"chat": "@username", "limit": 20, "offset": 0}` |
| `delete_scheduled_messages` | حذف پیام‌های زمان‌بندی‌شده | `{"chat": "@username", "message_ids": [10, 11]}` |
| `send_scheduled_now` | ارسال فوری پیام‌های زمان‌بندی‌شده | `{"chat": "@username", "message_ids": [10]}` |
| `click_callback_button` | کلیک روی دکمه شیشه‌ای پیام | `{"chat": "@bot", "message_id": 42, "row": 0, "column": 0}` |

### تاپیک‌های انجمن (۴ ابزار جدید)

| ابزار | کار | مثال |
|---|---|---|
| `list_forum_topics` | لیست تاپیک‌های سوپرگروه | `{"chat": "@forum_group", "limit": 20, "offset_topic": 0}` |
| `create_forum_topic` | ساخت تاپیک جدید | `{"chat": "@forum_group", "title": "پروژه‌ها", "icon_color": 7322096}` |
| `edit_forum_topic` | ویرایش عنوان، آیکون، بستن یا مخفی‌کردن تاپیک | `{"chat": "@forum_group", "topic_id": 11, "title": "عنوان جدید", "closed": false}` |
| `send_topic_message` | ارسال پیام در تاپیک | `{"chat": "@forum_group", "topic_id": 11, "text": "سلام", "reply_to": 15}` |

### استوری‌ها و نزدیک‌ها (۷ ابزار جدید)

| ابزار | کار | مثال |
|---|---|---|
| `list_stories` | لیست استوری‌های مخاطبین | `{"limit": 20, "offset": 0}` |
| `get_user_stories` | استوری‌های یک کاربر | `{"user": "@username", "limit": 50, "offset": 0}` |
| `mark_stories_read` | خوانده‌شده کردن استوری‌ها | `{"user": "@username", "max_id": 7}` |
| `hide_stories` | مخفی‌کردن یا نمایش دوباره استوری کاربر | `{"user": "@username", "hidden": true}` |
| `download_story` | دانلود رسانه استوری | `{"user": "@username", "story_id": 7, "filename": "story.jpg"}` |
| `post_story` | انتشار استوری جدید | `{"file_path": "/path/photo.jpg", "caption": "روز خوبی بود", "period": 86400, "privacy": "all"}` |
| `list_nearby_users` | کاربران نزدیک آنلاین | `{"latitude": 35.7, "longitude": 51.4, "limit": 20, "online_only": true}` |

### مخاطبین (۷ ابزار جدید)

| ابزار | کار | مثال |
|---|---|---|
| `list_contacts` | لیست مخاطبین | `{"search": "علی", "limit": 50, "offset": 0}` |
| `add_contact` | افزودن مخاطب با شناسه یا شماره | `{"phone": "+989120000000", "first_name": "سارا", "last_name": "احمدی"}` |
| `delete_contact` | حذف مخاطب | `{"user": "@username"}` |
| `block_contact` | بلاک کردن کاربر | `{"user": "@username"}` |
| `unblock_contact` | آنبلاک کردن کاربر | `{"user": "@username"}` |
| `list_blocked_contacts` | لیست بلاک‌شده‌ها | `{"limit": 50, "offset": 0}` |
| `list_deleted_accounts` | حساب‌های حذف‌شده در گفتگوها | `{"limit": 50, "offset": 0}` |

### رسانه‌های بیشتر (۵ ابزار جدید)

| ابزار | کار | مثال |
|---|---|---|
| `send_audio` | ارسال آهنگ با metadata | `{"chat": "@username", "file_path": "/path/song.mp3", "title": "نام آهنگ", "performer": "خواننده", "duration": 180}` |
| `send_album` | ارسال آلبوم ۲ تا ۱۰ فایلی | `{"chat": "@username", "file_paths": ["/path/a.jpg", "/path/b.jpg"], "caption": "آلبوم", "reply_to": 5}` |
| `send_gif_file` | ارسال گیف محلی | `{"chat": "@username", "file_path": "/path/fun.gif", "caption": "خنده‌دار"}` |
| `send_location` | ارسال موقعیت مکانی | `{"chat": "@username", "latitude": 35.7, "longitude": 51.4}` |
| `send_contact` | ارسال کارت مخاطب | `{"chat": "@username", "phone_number": "+989120000000", "first_name": "سارا", "last_name": "احمدی"}` |

> در `download_media` حالا پارامتر `media_type` هم هست؛ مثلاً `{"chat": "@username", "message_id": 5, "media_type": "voice"}` فقط اگر رسانه ویس باشد دانلود می‌کند.

### حساب و امنیت (۵ ابزار جدید)

| ابزار | کار | مثال |
|---|---|---|
| `get_account_info` | اطلاعات کامل حساب فعلی | `{}` |
| `list_active_sessions` | لیست نشست‌های فعال | `{"limit": 50, "offset": 0}` |
| `logout_session` | خروج از یک نشست مشخص | `{"session_hash": "123456789"}` |
| `logout_other_sessions` | خروج از همه نشست‌های دیگر | `{}` |
| `update_profile` | تغییر نام یا بیوگرافی | `{"first_name": "امیر", "about": "برنامه‌نویس"}` |

### پوشه‌ها و آرشیو (۴ ابزار جدید)

| ابزار | کار | مثال |
|---|---|---|
| `list_folders` | لیست پوشه‌های چت | `{"limit": 50, "offset": 0}` |
| `get_folder_chats` | لیست گفتگوهای یک پوشه | `{"folder_id": 2, "limit": 20, "offset_id": 0}` |
| `get_folder_messages` | آخرین پیام‌های یک پوشه | `{"folder_id": 2, "limit": 20, "offset": 0}` |
| `unarchive_chat` | خارج کردن چت از آرشیو | `{"chat": "@username"}` |

---

## ساختار پروژه

```text
telegram-mcp/
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
├── src/telegram_mcp/
│   ├── __init__.py
│   ├── __main__.py          # python -m telegram_mcp
│   ├── cli.py               # serve / login / status / logout
│   ├── client.py            # مدیریت کلاینت Telethon و جریان لاگین
│   ├── config.py            # خواندن env بدون credential در کد
│   ├── errors.py            # خطاهای فارسی و ترجمه خطاهای Telethon
│   ├── logging_utils.py     # لاگ stderr با پاک‌سازی secretها
│   ├── serializers.py       # تبدیل آبجکت‌های Telethon به JSON تمیز
│   ├── server.py            # ساخت MCPServer و اجرای stdio/HTTP
│   ├── services/            # منطق دامنه: chats, messages, messages_extra, media,
│   │                        # topics, stories, contacts, groups, users, saved, stickers,
│   │                        # interactions, presence, feed, folders, account_extra
│   └── tools/               # ثبت ۱۰۴ ابزار MCP با پارامترهای مستند
└── tests/                   # تست‌های واحد mock، بدون اتصال واقعی به تلگرام
```

---

## تست‌ها

همه تست‌ها با mock نوشته شده‌اند و **هیچ اتصالی به تلگرام واقعی ندارند**. نیازی به `api_id`، `api_hash`، شماره تلفن یا اینترنت برای تست‌ها نیست.

```bash
source .venv/bin/activate
pytest
```

پوشش تست‌ها:

- `test_config.py`: اعتبارسنجی env، بارگذاری `.env` از پوشه جاری، عدم افشای secret.
- `test_errors.py`: ترجمه خطاهای Telethon به کد و پیام فارسی، مخفی‌ماندن جزئیات خام.
- `test_logging.py`: پاک‌سازی `api_hash`، شماره تلفن، کد و رمز در لاگ؛ نوشتن فقط روی stderr.
- `test_serializers.py`: تبدیل کاربر، چت، پیام، ریپلای، فوروارد، رسانه، نظرسنجی، دکمه، ری‌اکشن و دیالوگ.
- `test_manager.py`: جریان لاگین با کد فایل/آرگومان، 2FA، کد اشتباه/منقضی، وضعیت، خروج و نشست.
- `test_services_messages.py`: صفحه‌بندی، فیلتر تاریخ/فرستنده/جستجو، ارسال، دکمه‌ها، ویرایش، حذف، فوروارد، پین، تیک خواندن و اعتبارسنجی پارامترها.
- `test_services_media.py`: ارسال فایل/عکس/ویس/ویدیو، کپشن، دانلود امن و جلوگیری از path traversal.
- `test_services_groups.py`: ساخت گروه/کانال، اعضا، ادمین، ترک، جوین با لینک‌های مختلف و لیست/جستجوی اعضا.
- `test_services_chats_users.py`: فیلترهای چت، جستجو، اطلاعات کامل، آرشیو/پین/خوانده‌نشده و پروفایل کاربر.
- `test_services_extras.py`: استیکر، گیف، ایموجی، نظرسنجی، رأی، ری‌اکشن، وضعیت، تایپ و خوراک کانال.
- `test_services_messages_extra.py`: پیام‌های سنجاق‌شده، جستجوی سراسری، خوانندگان پیام، لینک پیام، کپی، فوروارد گروهی، درفت‌ها، پیام‌های زمان‌بندی‌شده و کلیک دکمه شیشه‌ای.
- `test_services_topics_stories.py`: تاپیک‌های انجمن، استوری‌ها (خواندن، سین، مخفی، دانلود، پست)، کاربران نزدیک و اعتبارسنجی.
- `test_services_contacts_account.py`: مخاطبین، افزودن با شماره، بلاک/آنبلاک، بلاک‌شده‌ها، حساب‌های حذف‌شده، اطلاعات کامل حساب، نشست‌های فعال، خروج از نشست‌ها و تغییر پروفایل.
- `test_services_folders_media_extra.py`: پوشه‌ها و پیام‌های پوشه، آن‌آرشیو، آهنگ با metadata، آلبوم، گیف محلی، لوکیشن، کارت مخاطب و انتخاب نوع رسانه در دانلود.
- `test_resilience_config.py`: پارس پروکسی SOCKS5 (URL و فیلدهای جدا)، `TELEGRAM_FLOOD_SLEEP_THRESHOLD`، پاس‌شدن پروکسی به کلاینت و ترجمه `FloodWaitError`/`FloodPremiumWaitError`.
- `test_tools.py`: ثبت هر ۱۰۴ ابزار، توضیح فارسی، اسکیمای پارامترها، پوشش `ok/data`، خطاهای فارسی و فراخوانی واقعی از طریق کلاینت in-memory خود MCP.

نتیجه اجرای تست‌ها در این نسخه: **۱۳۳ تست، همه پاس**.

---

## امنیت

- **هیچ credential واقعی در کد نیست.** فقط `TELEGRAM_API_ID`، `TELEGRAM_API_HASH` و بقیه متغیرهای محیطی خوانده می‌شوند.
- **فایل نشست مثل رمز است.** هر کسی به `*.session` دسترسی داشته باشد می‌تواند وارد حساب شود. آن را در گیت نگذارید، دسترسی فایل را محدود کنید (`chmod 600`) و در صورت لو رفتن از تلگرام خارج شوید (`telegram-mcp logout`) یا از بخش Devices تلگرام نشست را ببندید.
- **کد و رمز 2FA:** بعد از لاگین، `.telegram_code` و `.telegram_password` را پاک کنید. از گذاشتن رمز 2FA در `TELEGRAM_PASSWORD` ترجیحاً خودداری کنید؛ فایل با دسترسی محدود بهتر است.
- **لاگ‌ها:** همه لاگ‌ها به stderr می‌روند. فیلتر لاگ API hash، شماره تلفن، کد و رمزهای ثبت‌شده را با `***` جایگزین می‌کند. با این حال پیام‌های تلگرام را در لاگ نمی‌نویسیم و شما هم لاگ `DEBUG` را عمومی نکنید.
- **HTTP:** احراز هویت ندارد؛ فقط localhost یا پشت reverse proxy امن با TLS و احراز هویت.
- **حریم خصوصی:** ابزارها با حساب شما کار می‌کنند و به همان چیزهایی دسترسی دارند که حساب شما دارد. خروجی ابزارها را فقط به ایجنت‌های مورد اعتماد بدهید.

---

## رفع اشکال

| مشکل | علت و راه‌حل |
|---|---|
| `CONFIG_ERROR: متغیر محیطی TELEGRAM_API_ID تنظیم نشده است` | `.env` را در پوشه‌ای که سرور را اجرا می‌کنید بگذارید یا `env` را در تنظیمات کلاینت MCP تعیین کنید. |
| `NOT_AUTHORIZED` | هنوز لاگین نکرده‌اید یا نشست باطل شده است. `telegram-mcp login` را اجرا کنید. |
| `AUTH_CODE_REQUIRED` | کد را در فیلد `code` بفرستید یا در `TELEGRAM_CODE_FILE` بگذارید و دوباره `telegram_login` را صدا بزنید. |
| `AUTH_2FA_REQUIRED` | رمز 2FA را در `password` بفرستید، `TELEGRAM_PASSWORD_FILE` بسازید یا `telegram-mcp login` را در ترمینال اجرا کنید. |
| `AUTH_CODE_INVALID` / `AUTH_CODE_EXPIRED` | کد اشتباه یا منقضی است. کد جدید را وارد کنید یا `telegram_login` را دوباره صدا بزنید تا کد تازه ارسال شود. |
| `SESSION_INVALID` | نشست باطل شده است. `telegram-mcp login` را دوباره اجرا کنید. |
| `CHAT_NOT_FOUND` | `chat` را با `list_chats` یا `search_chats` پیدا کنید. آیدی کانال‌ها معمولاً با `-100` شروع می‌شود. |
| `ADMIN_REQUIRED` / `CHAT_WRITE_FORBIDDEN` | حساب شما در آن گروه/کانال دسترسی لازم را ندارد. |
| `PRIVACY_RESTRICTED` | تنظیمات حریم خصوصی کاربر اجازه افزودن یا ارسال پیام را نمی‌دهد. |
| `FLOOD_WAIT` | تلگرام موقتاً محدود کرده است؛ تعداد ثانیه در پیام خطا آمده و باید صبر کنید. اگر `TELEGRAM_FLOOD_SLEEP_THRESHOLD` بزرگ‌تر از صفر باشد، Telethon تا سقف آن خودکار صبر می‌کند. |
| خطای اتصال با پروکسی SOCKS5 | `python-socks[asyncio]` را نصب کنید (`pip install -e .`) و `TELEGRAM_PROXY_URL` یا `TELEGRAM_PROXY_HOST`/`TELEGRAM_PROXY_PORT` را درست بگذارید. رمز پروکسی در لاگ پاک‌سازی می‌شود. |
| `MESSAGE_NOT_FOUND` | شناسه پیام اشتباه است یا پیام حذف شده است. |
| `MEDIA_ERROR: فایل پیدا نشد` | مسیر فایل روی همان ماشینی که سرور MCP اجرا می‌شود وجود ندارد. مسیر مطلق بدهید. |
| `download_media` خطای مسیر می‌دهد | فقط نام فایل بفرستید (مثل `photo.jpg`)، نه مسیر. پوشه مقصد `TELEGRAM_DOWNLOAD_DIR` است. |
| کلاینت MCP سرور را نمی‌بیند | مسیر مطلق فایل اجرایی `.venv/bin/telegram-mcp` را بدهید و مطمئن شوید `env` به پروسه می‌رسد. `telegram-mcp --version` و `telegram-mcp status` را جدا در ترمینال تست کنید. |
| اجرای HTTP از راه دور امن نیست | پیش‌فرض `127.0.0.1` است؛ برای remote حتماً reverse proxy با TLS و احراز هویت بگذارید. |

---

## لایسنس

MIT
