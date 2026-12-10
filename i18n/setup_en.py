"""Английские тексты мастера установки и удаления. Подключаются в i18n.EN.

Ключ — русский текст из installer.py (как и во всём проекте). Если ключа нет, показывается русский.
Строки с {...} форматируются через .format() уже после t().
"""

INSTALLER_EN = {
    "Как Mico будет отвечать": "How Mico will answer",
    "Это можно поменять потом в настройках.": "You can change this later in settings.",
    # установка: шаги и страницы
    "Копирую Mico AI в папку программ": "Copying Mico AI to the programs folder",
    "Создаю ярлык на рабочем столе": "Creating a desktop shortcut",
    "Настраиваю автозапуск": "Setting up startup with Windows",
    "Регистрирую Mico AI в Windows": "Registering Mico AI in Windows",
    "Сохраняю настройки": "Saving settings",
    "Я Mico AI, компаньон для Windows. Живу на рабочем столе, и я рядом, пока ты работаешь.": "I'm Mico AI, a companion for Windows. I live on your desktop and keep you company while you work.",
    "Открываю программы и сайты одной фразой: «открой блокнот» или «открой ютуб».": "I open apps and websites with one phrase: “open notepad” or “open youtube”.",
    "Громкость, яркость, Wi-Fi и Bluetooth: «громкость 30», «выключи Wi-Fi».": "Volume, brightness, Wi-Fi and Bluetooth: “volume 30”, “turn off Wi-Fi”.",
    "Ставлю таймер и напоминания: «таймер на 10 минут», «напомни через час позвонить».": "I set timers and reminders: “timer for 10 minutes”, “remind me in an hour to call”.",
    "Переключаю больше 130 настроек Windows и объясню, что каждая из них делает.": "I switch over 130 Windows settings and explain what each one does.",
    "Опасные команды, например выключение компьютера, я сначала спрошу «да или нет».": "For risky commands, like shutting down the PC, I'll ask “yes or no” first.",
    "Нажми F8 в любом окне — чат с Mico откроется мгновенно.": "Press F8 in any window to open the chat with Mico instantly.",
    "Ты можешь сказать «запомни», и я сохраню заметку. Потом спросишь — и я вспомню.": "Say “remember” and I'll save a note. Ask later, and I'll recall it.",
    "Скоро установка закончится. В меню Mico AI, по правому щелчку, есть всё, что я умею.": "Installation is almost done. The Mico AI right-click menu has everything I can do.",
    "не получилось, включи позже в настройках": "it failed, turn it on later in settings",
    "Установка Mico AI": "Install Mico AI",
    "Установка": "Installation",
    "Шаг 1 из 2": "Step 1 of 2",
    "Компаньон на рабочем столе. Понимает текст, управляет Windows и отвечает на вопросы через Mico Cloud.":
        "A companion on your desktop. It understands text, controls Windows and answers questions via Mico Cloud.",
    "Займёт около минуты.": "It takes about a minute.",
    "Параметры": "Options",
    "Запускать вместе с Windows": "Start with Windows",
    "Ярлык на рабочем столе": "Desktop shortcut",
    "Готовлюсь…": "Getting ready…",
    "Устанавливаю": "Installing",
    "Готово": "Done",
    "Запустить Mico AI": "Launch Mico AI",
    "Mico AI установлен и готов к работе.": "Mico AI is installed and ready to use.",
    "Далее": "Next",
    "Установить": "Install",
    "Назад": "Back",
    "Закрыть": "Close",
    "Не получилось: {err}. Если Mico AI открыт, закрой его и запусти установку снова.":
        "Failed: {err}. If Mico AI is open, close it and run the setup again.",

    # удаление: страницы и варианты
    "Удаление": "Uninstall",
    "Удаление Mico AI": "Uninstall Mico AI",
    "Удалить": "Uninstall",
    "Удалить Mico AI?": "Uninstall Mico AI?",
    "Программу удалим в любом случае. Остальное выбираешь сам.":
        "The program will be removed in any case. You choose the rest.",
    "Запись в «Приложениях» Windows удалится в любом случае.":
        "The entry in Windows Apps will be removed in any case.",
    "Автозапуск с Windows": "Startup with Windows",
    "Mico AI перестанет запускаться при входе в систему.": "Mico AI will stop starting when you sign in to Windows.",
    "История, настройки и напоминания": "History, settings and reminders",
    "Чат, память и напоминания. Оставь, если переустановишь Mico AI с прежними данными.":
        "Chat, memory and reminders. Keep these if you reinstall Mico AI with your existing data.",
    "Модели, которые скачал Mico AI": "Models downloaded by Mico AI",
    "Их могут использовать другие программы. Удаление освобождает место на диске.":
        "Other programs may use them. Removing them frees disk space.",
    "Программа Mico AI · {size} МБ": "Mico AI program · {size} MB",
    "Удаляю": "Removing",
    "Mico AI удалён": "Mico AI has been removed",
    "Удаление доступно только для установленной версии Mico AI.":
        "Uninstalling is only available for an installed copy of Mico AI.",

    # удаление: шаги и итог
    "Снимаю автозапуск": "Removing the startup entry",
    "Удаляю ярлык на рабочем столе": "Removing the desktop shortcut",
    "Удаляю модели Mico AI": "Removing Mico AI models",
    "Убираю запись из «Приложений» Windows": "Removing the entry from Windows Apps",
    "Почти готово": "Almost done",
    "не удалось удалить {names}": "could not remove {names}",
    "Не получилось: {err}": "Failed: {err}",
    "Не получилось": "Failed",
    "Удалено": "Removed",
    "Осталось по твоему выбору": "Kept as you chose",
    "Можно повторить позже.": "You can try again later.",
    "программа Mico AI": "Mico AI program",
    "ярлык на рабочем столе": "desktop shortcut",
    "запись в «Приложениях» Windows": "entry in Windows Apps",
    "автозапуск": "startup entry",
    "история и настройки": "history and settings",
    "модели Mico AI": "Mico AI models",
    "история и настройки в папке Mico AI (AppData)": "history and settings in the Mico AI folder (AppData)",
    'Как получить ключ {name}:': 'How to get a {name} key:',
    'Вставь ключ {name}': 'Paste your {name} key',
    '3. Скопируй токен. Он начинается с hf_ и показывается один раз.': '3. Copy the token. It starts with hf_ and is shown only once.',
    '4. Вставь его в поле ниже.': '4. Paste it in the field below.',
    '3. Вставь его в поле ниже.': '3. Paste it in the field below.',
    'Облачный API Groq: быстрее, запросы чата уходят провайдеру': 'Groq cloud API: faster; chat requests go to the provider',
    'Вставь ключ Groq': 'Paste your Groq key',
    'Ключ Groq уже встроен в Mico AI: вставлять его не нужно. На следующем шаге выбери модель.': 'The Groq key is already built into Mico AI: no need to paste it. Choose a model on the next step.',
    'Из России Groq может быть недоступен без VPN. Включи VPN, если чат не будет отвечать.': 'From Russia, Groq may be unavailable without a VPN. Turn on a VPN if the chat does not answer.',
    'В Groq уходит текст чата. Снимок экрана уходит туда только когда ты спрашиваешь «что на экране?», и на первый раз Mico спросит «да».': 'The chat text goes to Groq. A screen snapshot is sent there only when you ask "what is on the screen?", and Mico asks "yes" the first time.',
    'Загружаю модели…': 'Loading models…',
    'Выбери модель для ответов. Её потом можно поменять в настройках.': 'Choose the model for replies. You can change it later in settings.',
    'Модель Groq': 'Groq model',
    'Как получить ключ Groq:': 'How to get a Groq key:',
    'Из России Groq может быть недоступен без VPN. Включи VPN перед проверкой ключа и работой чата.': 'From Russia, Groq may be unavailable without a VPN. Turn on a VPN before checking the key and using chat.',
}

# умения на орбите живой сцены мастера
INSTALLER_EN.update({
    '«открой ютуб»': '“open youtube”',
    '«громкость 30»': '“volume 30”',
    '«таймер на 10 минут»': '“timer for 10 minutes”',
    '«включи тёмную тему»': '“turn on dark mode”',
    '«напомни через час»': '“remind me in an hour”',
    '«запомни: …»': '“remember: …”',
    '«агент, напиши маме»': '“agent, text Mom”',
    '«что ты умеешь?»': '“what can you do?”',
})
