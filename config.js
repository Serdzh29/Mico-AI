/* Настройки сайта Mico AI. Меняется только этот файл: новая версия, ссылка на загрузку, список выпусков.
   Номер версии в "version" должен совпадать с version.json: именно его проверяет сама программа при каждом запуске. */
window.MICOSITE = {
  version: 1201,
  /* Откуда скачивается программа. Сейчас: файл Mico.exe лежит рядом с сайтом.
     Если он хранится в другом месте (облако, хранилище R2, GitHub), впиши сюда полный адрес, например "https://…/Mico.exe". */
  download: "https://github.com/Serdzh29/Mico-AI/releases/latest/download/Mico.exe",
  /* Все выпуски: сверху самый новый. Для каждого можно указать свою ссылку url; нет ссылки: берётся download. */
  releases: [
    { version: 1201, date: "2026-12-01", current: true,
      ru: [
        "Голоса Coqui XTTS снова в строю: Устранена ошибка генерации речи с новыми версиями transformers — все 8 локальных студийных нейроголосов звучат чисто и работают офлайн.",
        "Облачные голоса Edge TTS и темп речи: Исправлено декодирование MP3-потока и настройка скорости — голоса Microsoft звучат без тишины и с выбранным темпом.",
        "Живая потоковая озвучка: Сохранены пробелы между частями ответа, а блоки программного кода больше не зачитываются голосом.",
        "Полоска загрузки в цвет Mico: Индикатор скачивания окрашивается в выбранный тобой цвет Mico и бесшовно движется по кругу, а повторный клик по кнопке выбора модели закрывает меню.",
        "Карточка PC Doctor прямо в чате: Скажи «проверь мой ПК» — процессор, память, диски и советы появятся наглядной карточкой прямо в переписке, ничего не меняя в системе.",
        "Команды и сценарии в «Действия на ПК» и обновлённая База знаний: Быстрые фразы и многошаговые сценарии объединены в современном редакторе, а окно Базы знаний получило чистый дизайн с открытием файлов прямо из результатов.",
        "Подключения с защитой секретов: Почта IMAP/SMTP, календарь ICS, Telegram-бот и ленты RSS/Atom; ключи защищены Windows DPAPI, а отправка всегда ждёт твоего «да».",
        "Точный поиск, темы и безопасность: Слово «отмени» надёжно останавливает опасное действие или выключение ПК, поиск по чатам учитывает «е/ё», а смена темы сразу обновляет открытые окна."
      ],
      en: [
        "Coqui XTTS voices restored: Fixed the speech generation error with newer transformers versions — all 8 local studio neural voices speak clearly and work offline.",
        "Edge TTS cloud voices & speech rate: Fixed MP3 stream decoding and speed tuning — Microsoft voices now play cleanly at your chosen pace.",
        "Smooth streaming speech: Spaces between streamed chunks are preserved, and code blocks are never read aloud.",
        "Download bar in Mico’s color: The download progress bar uses your chosen Mico accent color with a seamless wrap-around animation, and clicking the model picker button again toggles it closed.",
        "PC Doctor card right in chat: Say “check my PC” — CPU, memory, disk metrics and tips appear as a rich card right in the chat without changing anything in Windows.",
        "Commands & Scenarios in PC Actions + refreshed Knowledge Base: Quick phrases and multi-step scenarios are now unified in a clean editor, and Knowledge Base features a modern design with one-click file opening.",
        "Connectors with protected secrets: IMAP/SMTP mail, ICS calendar, Telegram bot and RSS/Atom feeds; secrets are encrypted via Windows DPAPI, and sending always asks for your “yes”.",
        "Accurate search, themes & safety: Saying “cancel” reliably aborts pending confirmations or shutdown timers, chat search handles “е/ё”, and theme changes update open windows immediately."
      ]
    },
    { version: 1131, date: "2026-11-30",
      ru: [
        "Плавное окно «Что нового»: Мягкое появление Mico, прокручиваемые широкие карточки изменений и последовательная анимация.",
        "Обновлённые Skills Studio и Knowledge Base: Удобная библиотека навыков со счётчиком шагов, карточки результатов поиска по документам и кнопки «В чат» прямо из настроек инструментов.",
        "Голос и единая шкала загрузки: Явная сборка аудио-модулей Coqui XTTS и общая плавная шкала загрузки голоса и распознавания Whisper без скачков к началу."
      ],
      en: [
        "Smoother What’s New window: Gentle Mico entrance, wide scrollable release cards and staggered reveal animations.",
        "Refined Skills Studio & Knowledge Base: Clean skill library with step counter, source-cited document search cards and “To chat” shortcuts in Tools settings.",
        "Voice & unified loading bar: Explicit packaging of Coqui XTTS audio modules and one smooth progress scale across voice and Whisper loading without resets."
      ]
    },
    { version: 1129, date: "2026-11-29",
      ru: [
        "Mico Flow без лишних повторов: Запуск безопасных программ (Блокнот, Калькулятор, Paint, Проводник) без лишнего подтверждения и защита от повторных вызовов.",
        "Честная проверка голосов Coqui: Проверка дикторов XTTS и запрет говорить старым голосом, пока загружается новый."
      ],
      en: [
        "Cleaner Mico Flow execution: Safe launch for Notepad, Calculator, Paint and Explorer without extra prompts, plus duplicate-step protection.",
        "Strict Coqui speaker checks: Verified XTTS speaker list and ensured the previous voice never speaks while a newly selected engine loads."
      ]
    },
    { version: 1128, date: "2026-11-28",
      ru: [
        "Новые рабочие инструменты: Первые выпуски Mico Skills Studio, карточек прогресса агента с самопроверкой (Self-Verification), диагностики PC Doctor, Подключений и локальной базы знаний Knowledge Base."
      ],
      en: [
        "New productivity tools: Introduced Mico Skills Studio, live agent progress cards with Self-Verification, PC Doctor diagnostics, Connectors and local Knowledge Base."
      ]
    },
    { version: 1127, date: "2026-11-27",
      ru: ["Только облако Mico: Ответы идут через облако Mico без ключей. Первая настройка больше не предлагает выбор, где отвечать: всё работает в облаке.", "Что умеет каждая модель: Под плитками моделей в первой настройке показано описание выбранной модели: что она умеет и для каких задач предназначена. Mico-4 отвечает быстро или вдумчиво, Mico-3 Lite — самая быстрая.", "Окно «О программе»: Переделано: логотип Mico, номер версии и список изменений карточками, чтобы сразу было видно, что нового.", "«Управление с телефона»: В настройках раздел Telegram называется «Управление с телефона» и отмечен значком телефона.", "Проверка версии: Mico правильно читает номер версии 1127 и не путает его с посторонними числами. Если вышла новая версия, он попросит обновиться.", "Экран обновления: Если нужна новая версия, Mico стоит ниже надписи «Нужно обновить Mico» и не закрывает текст.", "Короче первая настройка: Вступление Mico Cloud с анимацией и примерами запросов убрано: настройка сразу ведёт к практике команд.", "Кнопки и примеры: «Назад» и «Дальше» одной ширины с новым стилем: градиент, светлая кромка и стеклянная заливка. Пример на экране сдвинут ближе к центру."],
      en: ["Mico Cloud only: Answers come through Mico Cloud with no keys. First-run setup no longer asks where to answer: everything runs in the cloud.", "What each model is for: Under the model tiles in first-run setup you now see a description of the chosen model: what it does and what tasks it suits. Mico-4 answers quickly or thinks deeper, Mico-3 Lite is the fastest.", "About window: Redesigned: the Mico logo, the version number and the list of changes as cards, so what is new is visible at a glance.", "Control from your phone: In settings the Telegram section is called “Control from your phone” and marked with a phone icon.", "Version check: Mico now reads version 1127 correctly and no longer confuses it with unrelated numbers. When a new version is out, it asks you to update.", "Update screen: When an update is needed, Mico stands below the “Mico needs an update” text and no longer covers it.", "Shorter first-run setup: The Mico Cloud intro with its animation and example questions is removed: setup goes straight to command practice.", "Buttons and examples: “Back” and “Next” are the same width with a new style: a gradient, a light edge and glass fill. The example on screen moved closer to the centre."] }
  ]
};
