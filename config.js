/* Настройки сайта Mico AI. Меняется только этот файл: новая версия, ссылка на загрузку, список выпусков.
   Номер версии в "version" должен совпадать с version.json: именно его проверяет сама программа при каждом запуске. */
window.MICOSITE = {
  version: 2612,
  /* Откуда скачивается программа. Сейчас: файл Mico.exe лежит рядом с сайтом.
     Если он хранится в другом месте (облако, хранилище R2, GitHub), впиши сюда полный адрес, например "https://…/Mico.exe". */
  download: "https://github.com/Serdzh29/Mico-AI/releases/latest/download/Mico.exe",
  /* Все выпуски: сверху самый новый. Для каждого можно указать свою ссылку url; нет ссылки: берётся download. */
  releases: [
    { version: 2612, date: "2026-12-11", current: true,
      ru: [
        "Mico Lens прямо в чате: нажми Alt+Shift+L и обведи любую область экрана — встроенный локальный двуязычный Windows OCR (RU + EN) мгновенно читает текст и открывает интерактивную карточку прямо в чате Mico с режимами Объяснить, Перевести, Текст и Решить.",
        "Машина времени рабочего дня прямо в чате: современная зашифрованная карточка без видеозаписи экрана с плитками активности, живым поиском по окнам и папкам и восстановлением рабочих окон в один клик.",
        "Mico Routines: суперкоманды одной фразой («вечер», «утро», «кино», «глубокий фокус») — понятный визуальный конструктор в «Настройки → Действия на ПК → Mico Routines» и карточка выполнения шагов прямо в чате.",
        "Умные функции для ПК: раскладка окон и рабочие сцены, микшер звука по приложениям, дробные таймеры выключения («1.5 часа», «полтора часа»), порядок в Загрузках и на Рабочем столе, конвертация фото и склейка PDF.",
        "Глубокая оптимизация и единая иконка: в 2.4× ускорен анализ нагрузки ПК, сокращены лишние системные вызовы в трекере и проверках диска, а фирменная иконка Mico строго закреплена во всех окнах, трее и ярлыках."
      ],
      en: [
        "Mico Lens: press Alt+Shift+L and drag over any screen area — built-in local bilingual Windows OCR (RU + EN) reads the text instantly while a compact floating card explains errors, translates, copies text or solves tasks right next to your selection.",
        "Workday Time Machine (local & private): encrypted timeline of open windows, folders, documents and workspace snapshots with no video recording. Ask what you opened yesterday or restore windows from before lunch in one click.",
        "Smart PC suite polish: window tiling & scenes, per-app audio mixer, fractional shutdown timers (1.5 hours), Downloads & Desktop organizer, image conversion and PDF merge.",
        "Deep performance optimization & unified icon: 2.4× faster PC load sampling, 95% fewer background tracker calls, and one consistent official Mico icon across windows, tray and shortcuts."
      ]
    },
    { version: 2512, date: "2026-12-10", current: false,
      ru: [
        "Умный агент Mico Flow: надёжный ввод русского и английского текста в любых приложениях Windows (Telegram, MAX, WhatsApp, браузеры), плавная прокрутка списков без ложных остановок и закреплённая панель «✓ Разрешить / ✕ Отклонить» прямо над полем ввода чата.",
        "Тёплый графитовый дизайн настроек: карточки и боковая панель переведены в чистый тёплый графит без синего оттенка, переработаны все анимации переключателей, детализированы зимний колпак Mico и праздничное оформление.",
        "Удобство настроек: смена языка интерфейса сразу аккуратно перезапускает Mico AI, кнопка «О программе» открывает карточку версии и изменений, а смена модели в настройках мгновенно обновляет индикатор модели внизу чата.",
        "Производительность и лёгкий вес (~50 МБ): быстрый запуск и отклик интерфейса, плавный стриминг ответов, ноль лагов при открытии «Спросить Mico»."
      ],
      en: [
        "Smarter Mico Flow agent: reliable Russian & English text typing across Windows apps (Telegram, MAX, WhatsApp, browsers), smooth list scrolling without false loop stops, and a pinned “✓ Allow / ✕ Decline” confirmation bar right above the chat input.",
        "Warm graphite Settings palette: cards and sidebar redesigned in clean warm charcoal without blue tint, all switch animations refreshed, plus a more detailed winter Santa hat and festive effects.",
        "Smoother Settings UX: changing interface language cleanly restarts Mico AI automatically, the About button opens the release card, and switching models in Settings immediately syncs the chat model pill.",
        "Speed & lightweight ~50 MB build: faster startup and UI responsiveness, smooth response streaming, and lag-free “Ask Mico” explanations."
      ]
    },
    { version: 1201, date: "2026-12-01", current: false,
      ru: [
        "Лёгкий и быстрый релиз: убраны тяжёлые локальные модули, сборка Mico.exe уменьшилась до ~50 МБ, а запуск и отклик стали заметно быстрее.",
        "Карточка PC Doctor прямо в чате: Скажи «проверь мой ПК» — процессор, память, диски и советы появятся наглядной карточкой прямо в переписке, ничего не меняя в системе.",
        "Команды и сценарии в «Действия на ПК» и обновлённая База знаний: Быстрые фразы и многошаговые сценарии объединены в современном редакторе, а окно Базы знаний получило чистый дизайн с открытием файлов прямо из результатов.",
        "Точный поиск, темы и безопасность: Слово «отмени» надёжно останавливает опасное действие или выключение ПК, поиск по чатам учитывает «е/ё», а смена темы сразу обновляет открытые окна."
      ],
      en: [
        "Lightweight & fast release: removed heavy local modules, slimming Mico.exe down to ~50 MB with noticeably faster startup and UI responsiveness.",
        "PC Doctor card right in chat: Say “check my PC” — CPU, memory, disk metrics and tips appear as a rich card right in the chat without changing anything in Windows.",
        "Commands & Scenarios in PC Actions + refreshed Knowledge Base: Quick phrases and multi-step scenarios are now unified in a clean editor, and Knowledge Base features a modern design with one-click file opening.",
        "Accurate search, themes & safety: Saying “cancel” reliably aborts pending confirmations or shutdown timers, chat search handles “е/ё”, and theme changes update open windows immediately."
      ]
    },
    { version: 1131, date: "2026-11-30",
      ru: [
        "Плавное окно «Что нового»: Мягкое появление Mico, прокручиваемые широкие карточки изменений и последовательная анимация.",
        "Обновлённые Skills Studio и Knowledge Base: Удобная библиотека навыков со счётчиком шагов, карточки результатов поиска по документам и кнопки «В чат» прямо из настроек инструментов."
      ],
      en: [
        "Smoother What’s New window: Gentle Mico entrance, wide scrollable release cards and staggered reveal animations.",
        "Refined Skills Studio & Knowledge Base: Clean skill library with step counter, source-cited document search cards and “To chat” shortcuts in Tools settings."
      ]
    },
    { version: 1129, date: "2026-11-29",
      ru: [
        "Mico Flow без лишних повторов: Запуск безопасных программ (Блокнот, Калькулятор, Paint, Проводник) без лишнего подтверждения и защита от повторных вызовов."
      ],
      en: [
        "Cleaner Mico Flow execution: Safe launch for Notepad, Calculator, Paint and Explorer without extra prompts, plus duplicate-step protection."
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
