"""Interface texts in English and Persian."""
_lang = "en"

T = {
    "app_title": ("SubBridge - video subtitle translator", "SubBridge - مترجم زیرنویس ویدیو"),
    "jobs": ("Videos", "ویدیوها"),
    "new_job": ("+ New video", "+ ویدیوی جدید"),
    "input_label": ("YouTube (or other) link, or a video file - you can also drag a file here",
                    "لینک یوتیوب (یا سایت‌های دیگر)، یا فایل ویدیو - می‌توانید فایل را اینجا بکشید"),
    "browse": ("Choose file…", "انتخاب فایل…"),
    "name": ("Short name (optional)", "نام کوتاه (اختیاری)"),
    "spoken": ("Spoken language", "زبان گفتار"),
    "target": ("Translate into", "ترجمه به"),
    "detect": ("Detect automatically", "تشخیص خودکار"),
    "start": ("Start", "شروع"),
    "cancel": ("Stop", "توقف"),
    "machine": ("This computer: {}", "این کامپیوتر: {}"),
    "settings": ("Settings", "تنظیمات"),
    "rules": ("Translation rules", "قوانین ترجمه"),
    "about": ("About", "درباره"),
    "open_folder": ("Open folder", "باز کردن پوشه"),
    "show_log": ("Details", "جزئیات"),
    "st_new": ("Starting…", "در حال شروع…"),
    "st_fetched": ("Video ready", "ویدیو آماده است"),
    "st_transcribed": ("Source subtitles ready - next: translation", "متن اصلی آماده است - مرحله‌ی بعد: ترجمه"),
    "st_translating": ("Translation in progress", "ترجمه در حال انجام"),
    "st_quotes": ("Quoted passages need their official translation", "متن‌های نقل‌قول‌شده ترجمه‌ی رسمی لازم دارند"),
    "st_translated": ("Translated - make the final video", "ترجمه آماده است - ساخت ویدیوی نهایی"),
    "st_done": ("Done", "تمام شد"),
    "working": ("Working…", "در حال کار…"),
    "tr_auto": ("Translate automatically ({})", "ترجمه‌ی خودکار ({})"),
    "tr_manual_head": ("Manual translation with a chat (Claude, ChatGPT, Gemini…), for each part:\n"
                       "1. Click “Copy part” below.\n"
                       "2. Open a new chat, paste it and send it.\n"
                       "3. Copy the whole answer (lines like 12|translation).\n"
                       "4. Click “Paste answer” - it is saved right away.",
                       "ترجمه‌ی دستی با چت (Claude، ChatGPT، Gemini و…)، برای هر بخش:\n"
                       "۱. روی «کپی بخش» بزنید.\n"
                       "۲. یک چت جدید باز کنید، متن را بچسبانید و بفرستید.\n"
                       "۳. کل جواب را کپی کنید (خط‌هایی مثل 12|ترجمه).\n"
                       "۴. روی «چسباندن جواب» بزنید؛ همان لحظه ثبت می‌شود."),
    "paste_answer": ("Paste answer from clipboard", "چسباندن جواب از کلیپ‌بورد"),
    "or_type": ("…or paste/edit it here and click “Import answer”:", "…یا اینجا بچسبانید/ویرایش کنید و «ثبت جواب» را بزنید:"),
    "nothing_to_paste": ("The clipboard has no lines like 12|translation. Copy the chat's answer first.",
                         "کلیپ‌بورد خطی مثل 12|ترجمه ندارد. اول جواب چت را کپی کنید."),
    "part": ("Part {} of {}", "بخش {} از {}"),
    "copy_part": ("Copy part {}", "کپی بخش {}"),
    "copied": ("Copied to the clipboard", "کپی شد"),
    "paste_here": ("Paste the chat's answer here (lines like  12|translation)", "جواب چت را اینجا بچسبانید (خط‌هایی مثل  12|ترجمه)"),
    "import": ("Import answer", "ثبت جواب"),
    "imported": ("{} lines saved; {} still missing", "{} خط ثبت شد؛ {} خط باقی مانده"),
    "q_head": ("These passages were read word for word from a published text. Paste the official translation of each one; "
               "the rest of the line is already translated.",
               "این بخش‌ها عیناً از یک متن منتشرشده خوانده شده‌اند. ترجمه‌ی رسمی هر کدام را وارد کنید؛ بقیه‌ی خط ترجمه شده است."),
    "q_ref": ("Reference", "مرجع"),
    "q_time": ("Time", "زمان"),
    "q_source": ("What is heard", "متن اصلی"),
    "q_official": ("Official translation (paste here)", "ترجمه‌ی رسمی (اینجا بچسبانید)"),
    "q_fill_api": ("Place them automatically", "جایگذاری خودکار"),
    "q_copy": ("Copy prompt for the chat", "کپی متن برای چت"),
    "crash_title": ("SubBridge closed unexpectedly", "SubBridge ناگهان بسته شد"),
    "crash_text": ("Last time SubBridge closed unexpectedly. A report was saved in:\n{}\n\n"
                   "If you want help, send the files subbridge.log and crash.log from that folder.",
                   "دفعه‌ی قبل SubBridge ناگهان بسته شد. گزارشش در این پوشه ذخیره شده:\n{}\n\n"
                   "برای کمک گرفتن، فایل‌های subbridge.log و crash.log همین پوشه را بفرستید."),
    "q_skip": ("Continue without official texts", "ادامه بدون ترجمه‌ی رسمی"),
    "q_insert": ("Insert the texts as typed", "گذاشتن متن‌ها همان‌طور که نوشته شده"),
    "edit_btn": ("Edit translation…", "ویرایش ترجمه…"),
    "edit_title": ("Edit translation - {}", "ویرایش ترجمه - {}"),
    "edit_help": ("Double-click a cell to change it. You can also paste corrected lines as  N|text  below "
                  "(only those lines change). Save, then make the video again.",
                  "برای تغییر، روی خانه دوبار کلیک کنید. می‌توانید خط‌های اصلاح‌شده را به شکل  N|متن  پایین پیست کنید "
                  "(فقط همان خط‌ها عوض می‌شوند). ذخیره کنید و بعد ویدیو را دوباره بسازید."),
    "edit_find": ("Search…", "جستجو…"),
    "edit_translation": ("Translation", "ترجمه"),
    "edit_paste": ("Replace lines (N|text):", "جایگزینی خط‌ها (N|متن):"),
    "edit_apply": ("Apply pasted lines", "اعمال خط‌های پیست‌شده"),
    "edit_applied": ("{} line(s) replaced in the table - press Save to keep them",
                     "{} خط در جدول عوض شد - برای ماندگاری، ذخیره را بزنید"),
    "edit_saved": ("Saved ({} change(s)). Make the video again to see them.",
                   "ذخیره شد ({} تغییر). برای دیدن تغییرها، ویدیو را دوباره بسازید."),
    "jobs_clear": ("Clear list", "پاک کردن لیست"),
    "jobs_clear_q": ("Remove all videos from this list? Their files stay in their folders.",
                     "همه‌ی ویدیوها از این لیست برداشته شوند؟ فایل‌هایشان در پوشه‌ها می‌مانند."),
    "jobs_hint": ("Right-click a video to remove or delete it.", "برای برداشتن یا حذف یک ویدیو، روی آن راست‌کلیک کنید."),
    "jobs_remove": ("Remove from list (keep files)", "برداشتن از لیست (فایل‌ها بمانند)"),
    "jobs_delete": ("Delete video and its files…", "حذف ویدیو و فایل‌هایش…"),
    "jobs_delete_q": ("Delete \"{}\" and all its files (video, subtitles)? This cannot be undone.",
                      "«{}» و همه‌ی فایل‌هایش (ویدیو، زیرنویس) حذف شوند؟ قابل برگشت نیست."),
    "s_keep_history": ("Keep a list of earlier videos (turn off to start with an empty list every time)",
                       "لیست ویدیوهای قبلی نگه داشته شود (خاموش: هر بار با لیست خالی شروع شود)"),
    "s_ref": ("Reference translations", "ترجمه‌های مرجع"),
    "s_ref_none": ("none (optional)", "ندارد (اختیاری)"),
    "s_ref_help": ("Optional text file with official translations, one per line:  REF|text  (for example  2:255|...). "
                   "With the option above on, passages read word for word are filled in from this file automatically.",
                   "فایل متنی اختیاری با ترجمه‌های رسمی، هر خط یکی:  REF|متن  (مثلاً  2:255|...). "
                   "وقتی گزینه‌ی بالا روشن است، متن‌هایی که کلمه‌به‌کلمه خوانده می‌شوند خودکار از این فایل پر می‌شوند."),
    "font_title": ("Check the font", "بررسی فونت"),
    "font_not_found": ("The font \"{}\" was not found on this computer, so another font will be used.{}",
                       "فونت «{}» روی این کامپیوتر پیدا نشد و فونت دیگری استفاده می‌شود.{}"),
    "font_variable": ("\"{}\" is a variable font. Burned-in subtitles can show empty squares with such fonts "
                      "(for example before لا).{} Vazirmatn Medium (built in) does not have this problem.",
                      "«{}» یک فونت متغیر (variable) است و ممکن است در زیرنویس سوخته مربع خالی نشان دهد "
                      "(مثلاً قبل از لا).{} وزیرمتن Medium (همراه برنامه) این مشکل را ندارد."),
    "font_missing": ("\"{}\" has no shape for these characters, which would show as squares: {}",
                     "فونت «{}» این حروف را ندارد و به‌جایشان مربع نشان داده می‌شود: {}"),
    "font_continue": ("Burn the subtitles anyway?", "با این حال زیرنویس سوزانده شود؟"),
    "q_none": ("Fill in at least one official translation first.", "اول دست‌کم یک ترجمه‌ی رسمی وارد کنید."),
    "make_soft": ("Video with subtitle tracks (translation + original, selectable)", "ویدیو با زیرنویس جدا (ترجمه + اصلی، قابل انتخاب)"),
    "make_bi_hard": ("Burn bilingual subtitles (original + translation)", "زیرنویس سوخته‌ی دوزبانه (اصلی + ترجمه)"),
    "make_bi_srt": ("Bilingual subtitle file (.srt)", "فایل زیرنویس دوزبانه (.srt)"),
    "s_bi": ("Bilingual", "دوزبانه"),
    "s_bi_help": ("How the original-language line looks in bilingual burned-in subtitles. The translation uses the "
                  "“Burned-in subtitles” settings.",
                  "ظاهر خط زبان اصلی در زیرنویس سوخته‌ی دوزبانه. خط ترجمه از تنظیمات «زیرنویس سوخته» استفاده می‌کند."),
    "s_bi_pos": ("Position of the original", "جای متن اصلی"),
    "s_bi_top": ("Top of the picture", "بالای تصویر"),
    "s_bi_stack": ("Right above the translation", "درست بالای ترجمه"),
    "s_bi_margin": ("Distance from top", "فاصله از بالا"),
    "make_hard": ("Burn subtitles into the video", "زیرنویس سوخته روی تصویر"),
    "style": ("Subtitle style…", "ظاهر زیرنویس…"),
    "open_srt": ("Open subtitle file", "باز کردن فایل زیرنویس"),
    "made": ("Created: {}", "ساخته شد: {}"),
    "error": ("Error", "خطا"),
    "need_input": ("Enter a link or choose a file.", "یک لینک وارد کنید یا فایلی انتخاب کنید."),
    "need_key": ("Set the API key in Settings first, or choose manual translation.",
                 "اول کلید API را در تنظیمات وارد کنید، یا ترجمه‌ی دستی را انتخاب کنید."),
    # settings
    "s_general": ("General", "عمومی"),
    "s_ui_lang": ("Interface language", "زبان برنامه"),
    "s_restart": ("(applies after restart)", "(بعد از اجرای دوباره اعمال می‌شود)"),
    "s_jobs_dir": ("Folder for videos", "پوشه‌ی ویدیوها"),
    "s_recog": ("Speech recognition", "تبدیل گفتار به متن"),
    "s_model": ("Whisper model", "مدل Whisper"),
    "s_model_auto": ("Automatic (best for this computer)", "خودکار (بهترین برای این کامپیوتر)"),
    "s_cleanup": ("Audio cleanup", "تمیز کردن صدا"),
    "s_clean_off": ("Off", "خاموش"),
    "s_clean_light": ("Light (normal videos)", "ملایم (ویدیوهای معمولی)"),
    "s_clean_strong": ("Strong (old tapes, noisy rooms)", "قوی (نوارهای قدیمی، محیط پرنویز)"),
    "s_translation": ("Translation", "ترجمه"),
    "s_provider": ("Translate with", "ترجمه با"),
    "p_manual": ("Manual: copy/paste with a chat (free)", "دستی: کپی/پیست در چت (رایگان)"),
    "p_anthropic": ("Claude API (Anthropic)", "API کلود (Anthropic)"),
    "p_openai": ("OpenAI-compatible API (OpenAI, OpenRouter, Gemini, Ollama…)", "API سازگار با OpenAI (OpenAI، OpenRouter، Gemini، Ollama…)"),
    "s_key": ("API key", "کلید API"),
    "s_api_model": ("Model (empty = default)", "مدل (خالی = پیش‌فرض)"),
    "s_base": ("API address (OpenAI-compatible only)", "آدرس API (فقط سازگار با OpenAI)"),
    "s_protect": ("Mark passages read word for word from a published text, to insert their official translation",
                  "متن‌هایی که عیناً از یک منبع منتشرشده خوانده می‌شوند علامت بخورند تا ترجمه‌ی رسمی‌شان جایگزین شود"),
    "s_subs": ("Burned-in subtitles", "زیرنویس سوخته"),
    "s_font": ("Font", "فونت"),
    "s_size": ("Size", "اندازه"),
    "s_text_color": ("Text color", "رنگ متن"),
    "s_box": ("Background box", "کادر پس‌زمینه"),
    "s_box_color": ("Box color", "رنگ کادر"),
    "s_opacity": ("Box opacity %", "پررنگی کادر ٪"),
    "s_margin": ("Distance from bottom", "فاصله از پایین"),
    "setup_title": ("First-time setup", "راه‌اندازی اول"),
    "setup_text": ("SubBridge searches this computer once for the tools it needs and uses whatever is already there. "
                   "Only what is missing is downloaded, into SubBridge's own folder. After this, nothing is installed again.",
                   "SubBridge یک بار کل این کامپیوتر را برای ابزارهای لازم می‌گردد و از هر چه موجود است استفاده می‌کند. "
                   "فقط چیزهایی که نیست، داخل پوشه‌ی خود برنامه دانلود می‌شود. بعد از این دیگر چیزی نصب نمی‌شود."),
    "setup_scanning": ("Searching this computer… (a few minutes at most)", "در حال جستجوی کامپیوتر… (حداکثر چند دقیقه)"),
    "setup_item": ("Prerequisite", "پیش‌نیاز"),
    "setup_status": ("Status", "وضعیت"),
    "setup_where": ("Where / download size", "محل / حجم دانلود"),
    "setup_found": ("✓ found", "✓ موجود است"),
    "setup_missing": ("⬇ will be downloaded", "⬇ دانلود می‌شود"),
    "setup_start": ("Download what is missing and finish", "دانلود موارد لازم و پایان راه‌اندازی"),
    "setup_finish": ("Finish", "پایان"),
    "setup_ok": ("Setup complete. You can start.", "راه‌اندازی تمام شد. می‌توانید شروع کنید."),
    "setup_vpn": ("Tip: where YouTube, GitHub or Hugging Face are blocked, turn on a VPN for these downloads.",
                  "نکته: جاهایی که یوتیوب، گیت‌هاب یا Hugging Face مسدود است، برای این دانلودها VPN را روشن کنید."),
    "recheck": ("Search for prerequisites again", "جستجوی دوباره‌ی پیش‌نیازها"),
    "save": ("Save", "ذخیره"),
    "close": ("Close", "بستن"),
    "rules_help": ("One rule per line. Lines starting with # are ignored. Example:  machine learning → یادگیری ماشین",
                   "هر خط یک قانون. خط‌هایی که با # شروع می‌شوند نادیده گرفته می‌شوند. مثال:  machine learning → یادگیری ماشین"),
    "about_text": (
        "SubBridge {}\n\nTurns a video link or file into translated subtitles: existing subtitles or Whisper speech "
        "recognition, then translation by a language model, then a video with a subtitle track or burned-in subtitles.\n\n"
        "Only use it with videos you have the right to download, translate and share. Respect copyright and the terms "
        "of the sites you download from.\n\nFree software (MIT license).",
        "SubBridge {}\n\nیک لینک یا فایل ویدیو را به زیرنویس ترجمه‌شده تبدیل می‌کند: زیرنویس موجود یا تبدیل گفتار با "
        "Whisper، بعد ترجمه با مدل زبانی، و در آخر ویدیو با زیرنویس جدا یا سوخته.\n\n"
        "فقط برای ویدیوهایی استفاده کنید که حق دانلود، ترجمه و انتشارشان را دارید. حق نشر و قوانین سایت‌ها را رعایت کنید.\n\n"
        "نرم‌افزار آزاد (مجوز MIT)."),
}


def set_lang(lang: str) -> None:
    global _lang
    _lang = "fa" if lang == "fa" else "en"


def lang() -> str:
    return _lang


def tr(key: str, *args) -> str:
    en, fa = T.get(key, (key, key))
    s = fa if _lang == "fa" else en
    return s.format(*args) if args else s
