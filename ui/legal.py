"""Тексты ссылок под приветствием чата: «Подробнее», «Условия использования», «Конфиденциальность».
Опираются на PRIVACY.md и LICENSE. Меняешь поведение с данными — поправь и эти тексты. Только текст, без Qt.
Версия текстов: 2026.11 — GigaChat (ключ пользователя), Mico-4 через cloud.ru, агент (Windows-MCP и Playwright)."""
import i18n

_CSS = "<style>h3{margin:14px 0 4px 0;font-size:14px;} p,li{line-height:145%;} ul{margin-left:-14px;}</style>"

RU = {
    "about": ("О Mico AI", """
<p><b>Mico AI</b> — ИИ-компаньон для Windows 11. Он живёт на рабочем столе, отвечает на вопросы и помогает с делами на компьютере.</p>
<h3>Как Mico отвечает</h3>
<ul>
<li>Ответы на вопросы даёт <b>GigaChat (Сбер)</b>. Нужен ключ из кабинета GigaChat: он вводится в «Настройки → Модели и ключи» и хранится только на этом ПК.</li>
<li>Модель <b>Mico-4</b> работает через cloud.ru по отдельному ключу, который тоже хранится только на этом ПК.</li>
<li>Текст чата уходит в выбранную модель. Снимки экрана в чат не отправляются.</li>
<li>Стиль общения меняет манеру ответа: <b>творческий</b> — свободнее и с идеями, <b>сбалансированный</b> — посередине, <b>точный</b> — коротко и по делу.</li>
</ul>
<h3>Что Mico умеет</h3>
<ul>
<li>Открывать программы, папки и сайты; искать файлы.</li>
<li>Менять громкость, яркость, тему Windows; делать скриншоты.</li>
<li>Ставить таймеры, будильники и напоминания, вести календарь.</li>
<li>Разговаривать голосом: распознавание и озвучка работают на ПК.</li>
<li>Помнить разговор и рассказывать, что ты делал («что я делал час назад?»).</li>
</ul>
<h3>Агент (Windows-MCP и Playwright)</h3>
<p>Агент включается во вкладке «Агент» в настройках только после принятия отдельного соглашения. Задачи даются обычным сообщением в чате Mico.</p>
<h3>Безопасность</h3>
<p>Действия, которые меняют систему (выключение, службы, PowerShell, удаление), Mico выполняет только после твоего «да».</p>
<h3>Важно</h3>
<p>Ответы составляет ИИ, и он может ошибаться. Проверяй важное: цифры, даты, советы по здоровью, деньгам и закону.</p>
"""),
    "terms": ("Условия использования", """
<h3>1. Лицензия</h3>
<p>Mico AI распространяется по собственной лицензии (файл LICENSE). Все права защищены. Программой можно только пользоваться бесплатно: её нельзя изменять, копировать, распространять, выдавать за свою или перепродавать. Она предоставляется «как есть», без гарантий: автор не отвечает за ущерб от её использования.</p>
<h3>2. Ответы ИИ</h3>
<p>Ответы генерирует модель искусственного интеллекта. Они могут быть неточными или устаревшими. Не используй их вместо совета врача, юриста или финансового специалиста.</p>
<h3>3. Действия на компьютере</h3>
<p>Mico действует по твоим просьбам. Перед опасными действиями он спрашивает «да», и ответственность за подтверждённые команды лежит на тебе. Агент включается только после принятия его отдельного соглашения, и выключить его можно в любой момент.</p>
<h3>4. Что нельзя</h3>
<p>Не используй Mico для незаконных действий, обхода защиты, доступа к чужим данным и рассылки спама.</p>
<h3>5. Сторонние сервисы</h3>
<p>Если ты используешь GigaChat (Сбер), cloud.ru или погоду (Open-Meteo), действуют и правила этих сервисов.</p>
<h3>6. Обновления</h3>
<p>Раз в сутки Mico проверяет сайт Mico AI, вышла ли новая версия. Проверку можно выключить в настройках. Условия могут меняться вместе с новыми версиями.</p>
"""),
    "privacy": ("Конфиденциальность", """
<p>Mico AI работает на твоём компьютере. У Mico нет аккаунтов и регистрации, он не отправляет статистику и сбои разработчику.</p>
<h3>Что хранится на ПК</h3>
<p>Всё лежит в папке <b>%APPDATA%\\\\Mico</b>.</p>
<ul>
<li><b>История чатов, журнал команд, заметки, напоминания, календарь</b> — зашифрованы.</li>
<li><b>Журнал окон и программ</b> (какое окно было активно и сколько времени) зашифрован ключом Windows (DPAPI) и Fernet.</li>
<li><b>Факты о тебе.</b> То, что ты сам сказал («запомни, что…»), и привычки, которые повторились не меньше трёх раз. Фразы про здоровье, деньги, адрес, семью и пароли не сохраняются.</li>
<li><b>Ключи GigaChat и cloud.ru</b> хранятся в защищённом хранилище Windows (DPAPI), в открытом виде не сохраняются.</li>
<li><b>Настройки</b> (config.json) и журналы запуска лежат открытым текстом: в них нет переписок и паролей.</li>
<li><b>Скриншоты</b>, которые ты просил, — в папке «Изображения\\\\Mico».</li>
</ul>
<h3>Что уходит в интернет</h3>
<p>Только то, что нужно для включённой функции:</p>
<ul>
<li><b>GigaChat (Сбер)</b> — текст чата и его короткая история, по твоему ключу.</li>
<li><b>Mico-4 через cloud.ru</b> — текст чата и его короткая история, по твоему ключу cloud.ru.</li>
<li><b>Погода</b> — координаты в Open-Meteo.</li>
<li><b>Проверка версии</b> — запрос номера последней версии на сайте Mico AI раз в сутки. О тебе ничего не отправляется.</li>
</ul>
<p>Снимки экрана в GigaChat и cloud.ru не отправляются. Голос распознаётся и озвучивается на ПК, записи звука не сохраняются.</p>
<h3>Как управлять данными</h3>
<ul>
<li>«Настройки → Данные»: срок хранения истории и список «Что Mico AI знает», где можно удалить записи.</li>
<li>Скажи «что ты обо мне знаешь», «забудь факт N» или «забудь всё обо мне».</li>
<li>Ключи удаляются в «Настройки → Модели и ключи».</li>
<li>Удаление Mico может стереть и все данные — если отметишь это в мастере удаления.</li>
</ul>
<p>Полный текст — в файле PRIVACY.md в папке программы.</p>
"""),
}

EN = {
    "about": ("About Mico AI", """
<p><b>Mico AI</b> is an AI companion for Windows 11. It lives on your desktop, answers questions and helps with everyday tasks on your PC.</p>
<h3>How Mico answers</h3>
<ul>
<li>Answers come from <b>GigaChat (Sber)</b>. You need a GigaChat key: enter it in “Settings → Models and keys”. It is stored only on this PC.</li>
<li>The <b>Mico-4</b> model runs through cloud.ru with a separate key, also stored only on this PC.</li>
<li>Chat text is sent to the chosen model. Screenshots are not sent in chat.</li>
<li>The conversation style changes the tone: <b>creative</b> is freer and full of ideas, <b>balanced</b> sits in between, <b>precise</b> is short and to the point.</li>
</ul>
<h3>What Mico can do</h3>
<ul>
<li>Open apps, folders and websites; find files.</li>
<li>Change volume, brightness and the Windows theme; take screenshots.</li>
<li>Set timers, alarms and reminders, keep a calendar.</li>
<li>Talk by voice: speech recognition and speech run on your PC.</li>
<li>Remember the conversation and tell you what you were doing (“what was I doing an hour ago?”).</li>
</ul>
<h3>Agent (Windows-MCP and Playwright)</h3>
<p>The agent is turned on in the Agent tab of the settings only after you accept its separate terms. Tasks are given as ordinary messages in the Mico chat.</p>
<h3>Safety</h3>
<p>Actions that change your system (shutdown, services, PowerShell, deleting) run only after you say “yes”.</p>
<h3>Important</h3>
<p>Answers are written by AI and can be wrong. Double-check what matters: numbers, dates, and advice on health, money or law.</p>
"""),
    "terms": ("Terms of use", """
<h3>1. License</h3>
<p>Mico AI is distributed under its own license (see LICENSE). All rights reserved. You may only use the software, free of charge: it may not be modified, copied, redistributed, passed off as yours or resold. It is provided “as is”, without warranty; the author is not liable for damage caused by its use.</p>
<h3>2. AI answers</h3>
<p>Answers are generated by an AI model and may be inaccurate or outdated. Do not use them instead of advice from a doctor, lawyer or financial professional.</p>
<h3>3. Actions on your PC</h3>
<p>Mico acts on your requests. It asks for “yes” before risky actions, and you are responsible for the commands you confirm. The agent is turned on only after you accept its separate terms, and you can turn it off at any time.</p>
<h3>4. Not allowed</h3>
<p>Do not use Mico for illegal activity, bypassing security, accessing other people’s data or sending spam.</p>
<h3>5. Third-party services</h3>
<p>If you use GigaChat (Sber), cloud.ru or weather (Open-Meteo), their own terms apply too.</p>
<h3>6. Updates</h3>
<p>Once a day Mico checks the Mico AI website for a new version. You can turn this off in settings. These terms may change with new versions.</p>
"""),
    "privacy": ("Privacy statement", """
<p>Mico AI runs on your computer. It has no accounts or sign-up and sends no statistics or crash reports to the developer.</p>
<h3>What is stored on your PC</h3>
<p>Everything is kept in <b>%APPDATA%\\\\Mico</b>.</p>
<ul>
<li><b>Chat history, command log, notes, reminders and calendar</b> are encrypted.</li>
<li><b>The window and app log</b> (which window was active and for how long) is encrypted with a Windows key (DPAPI) and Fernet.</li>
<li><b>Facts about you.</b> Things you said yourself (“remember that…”) and habits repeated at least three times. Phrases about health, money, address, family and passwords are not saved.</li>
<li><b>GigaChat and cloud.ru keys</b> are kept in the Windows secure store (DPAPI), never in plain text.</li>
<li><b>Settings</b> (config.json) and startup logs are plain text; they contain no chats or passwords.</li>
<li><b>Screenshots</b> you asked for are saved in “Pictures\\\\Mico”.</li>
</ul>
<h3>What goes online</h3>
<p>Only what an enabled feature needs:</p>
<ul>
<li><b>GigaChat (Sber)</b> — chat text and its short history, using your key.</li>
<li><b>Mico-4 via cloud.ru</b> — chat text and its short history, using your cloud.ru key.</li>
<li><b>Weather</b> — coordinates go to Open-Meteo.</li>
<li><b>Version check</b> — a request for the latest release number to the Mico AI website once a day. Nothing about you is sent.</li>
</ul>
<p>Screenshots are not sent to GigaChat or cloud.ru. Voice is recognized and spoken on your PC; audio is not recorded.</p>
<h3>Managing your data</h3>
<ul>
<li>“Settings → Data”: how long history is kept and “What Mico AI knows”, where you can delete entries.</li>
<li>Say “what do you know about me”, “forget fact N” or “forget everything about me”.</li>
<li>Keys can be removed in “Settings → Models and keys”.</li>
<li>Uninstalling can also erase all data if you tick it in the uninstaller.</li>
</ul>
<p>The full text is in PRIVACY.md in the program folder.</p>
"""),
}


def page(kind):
    """(заголовок, HTML) для «about», «terms» или «privacy» на языке интерфейса."""
    pages = EN if getattr(i18n, "LANG", "ru") == "en" else RU
    title, body = pages.get(kind, pages["about"])
    return title, _CSS + body
