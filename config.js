/* Настройки сайта Mico AI. Меняется только этот файл: новая версия, ссылка на загрузку, список выпусков.
   publishedBuild должен совпадать с version.json и meta version. Менять их только после загрузки и проверки EXE. */
window.MICOSITE = {
  version: 3012,
  publishedBuild: 3012, // Обновлять вместе с опубликованным Mico.exe
  /* Откуда скачивается программа. Сейчас используется последний выпуск на GitHub.
     Если он хранится в другом месте (облако, хранилище R2, GitHub), впиши сюда полный адрес, например "https://…/Mico.exe". */
  download: "https://github.com/Serdzh29/Mico-AI/releases/latest/download/Mico.exe",
  /* Все выпуски: сверху самый новый. Для каждого можно указать свою ссылку url; нет ссылки: берётся download. */
  releases: [
{
  "version": 3012,
  "date": "2026-12-30",
  "current": true,
  "ru": [
    "30 декабря 2026: публичная версия 3012 для Windows 11 x64. Предыдущий общедоступный выпуск — 2812 Reborn.",
    "При истечении тайм-аута видимая часть ответа сохраняется. Если провайдер не прислал текст, Mico сообщает о сбое и позволяет продолжить разговор.",
    "Одно нажатие на источник открывает только выбранную ссылку. Ссылки предыдущего веб-поиска не переносятся в несвязанный ответ.",
    "Исправлено первое голосовое приветствие при звонке, обновлены элементы звонка и переносы текста.",
    "Появились личные итоги 2026 в Studio. Отчёт строится на ПК по реальной локальной истории, без облачного запроса.",
    "Обновление проверяет архитектуру, сборку Windows и свободное место. Предыдущий EXE сохраняется для попытки отката в случае ошибки; данные профиля можно выборочно архивировать.",
    "Агент Windows получил имя Mico Pilot. Вход в Mico Browser показывает только анимированный анонс: открытие вкладок и браузерный агент запланированы на 2027 год."
  ],
  "en": [
    "30 December 2026: public version 3012 for Windows 11 x64. It follows 2812 Reborn.",
    "If a request times out, Mico keeps the visible partial reply or reports the failure when there is no text. You can continue in the same chat.",
    "Clicking a source opens only that link. Sources from an earlier web search no longer appear in an unrelated answer.",
    "The first call greeting is spoken; call controls and text wrapping have been refined.",
    "Studio adds a personal 2026 recap computed from real local history on your PC, without a cloud request.",
    "The updater checks the architecture, Windows build and free disk space. It retains the previous EXE for recovery if replacement fails; profile data can be archived selectively.",
    "The Windows agent is now named Mico Pilot. The Mico Browser entry only opens an animated announcement; browsing and the browser agent are planned for 2027."
  ]
},
{
  "version": 2812,
  "date": "2026-12-28",
  "current": false,
  "ru": [
    "Живой Mico AI начинает отдельный чат. Для возвращения к теме он учитывает сегодняшние беседы, а в начале дня может использовать вчерашние.",
    "При обычном запуске и автозапуске появляется заставка с сердечком и надписью в цвет Mico. Основное окно загружается в фоне.",
    "Compact и Studio используют общую историю текста и голоса. Боковая панель, недавние чаты и разделы настроек открываются с плавным переходом.",
    "На главной появились быстрые действия по контексту бесед и активности. В чате и настройках Mico стал крупнее.",
    "У Mico 17 эмоций. Он может менять выражение несколько раз за ответ и реагировать во время паузы. Точки размышления теперь справа над ним.",
    "Баланс повторяет выбранный цвет. Творческий и точный стили получают разные оттенки и перелив при выборе.",
    "Значки на рабочем столе, в «Пуске», трее и списке приложений меняют цвет. В системных уведомлениях вернулось анимированное сердечко.",
    "Голосовые встречи планируются в самом Mico. Выберите дату, время и тему. Для звонков из трея оставьте программу запущенной.",
    "Входящие звонки получили более тихую мелодию и кнопки ответа и отклонения. В разговоре можно включить субтитры.",
    "Орион, Атлас и Титан говорят о себе в мужском роде. Нова, Лира и Аврора — в женском. Смена действует со следующей реплики.",
    "В настройках появились поиск и раздел «Живой Mico». Там управляют инициативными сообщениями, звонками и подсказками.",
    "Управление API-ключами вынесено из моделей. Название и ключ вводятся на одной странице. Новый ключ становится активным после тестового запроса.",
    "Можно хранить несколько ключей под защитой Windows DPAPI, переименовывать их, выбирать активный и удалять ненужные.",
    "При включённом поиске Mico запрашивает источники для фактических вопросов. При неудаче повторяет попытку и сообщает, если подтвердить ответ не удалось.",
    "Ссылки под ответом раскрываются списком с названиями страниц и доменами. «Подробнее» и «Короче» учитывают исходный вопрос.",
    "Уточнения к отчёту и ответы на приветствие используют историю без обязательных ссылок. Для внешней проверки попросите найти источники.",
    "PC Doctor сохраняет показатели в истории отчёта. Если старая проверка содержит только сообщение о завершении, запустите её ещё раз.",
    "В ответах и карточках результатов исправлено отображение заголовков, выделений и математических формул с индексами.",
    "В «Документах» можно уточнить объём доклада, подготовить слайды в единой теме и экспортировать DOCX, PPTX и XLSX. Добавлена повторная попытка при пустом ответе модели.",
    "«Мой день» показывает сводку по программам. «Машина времени» позволяет выбрать дату, искать и сохранять снимки окон и папок.",
    "База знаний показывает ход индексации и причины пропуска файлов. Чтобы обновить результаты после изменений, повторите индексацию.",
    "Права на просмотр экрана и ввод для агента настраиваются отдельно. Постоянные разрешения можно отозвать.",
    "В версии 2812 по Ctrl+J доступны 17 инструментов Windows и «Телефон», ведущий в настройки «iPhone по Wi-Fi» для закрытого тестирования. Подключение iPhone остаётся в закрытом тестировании; старые JSON по-прежнему читаются в архивном Companion."
  ],
  "en": [
    "Mico starts a new conversation and can pick up today’s discussions or yesterday’s topics at the start of the day.",
    "Startup and Windows sign-in show a heart and an accent-colored wordmark while the app loads.",
    "Compact and Studio share text and voice history. Recent chats, sidebar and settings have smoother transitions.",
    "Home shortcuts reflect conversations and activity. Mico is larger in chat and settings.",
    "Mico can switch among 17 expressions during an answer or while idle. Thinking dots sit above the character on the right.",
    "Balanced follows the accent. Creative and Precise use separate colors with a shimmer on selection.",
    "Desktop, Start, tray and installed-app icons match your color. The animated heart returns in Windows notifications.",
    "Schedule a call inside Mico. Choose a date, time and topic. Keep the app running for tray calls.",
    "Incoming calls have a softer ringtone and answer and decline controls. Captions are available during calls.",
    "Orion, Atlas and Titan use masculine Russian forms. Nova, Lyra and Aurora use feminine forms. Changes apply on the next turn.",
    "Search settings and use Live Mico to manage proactive messages, calls and suggestions.",
    "API keys have their own page. Enter a name and a key together. A test request must succeed before activation.",
    "Keep multiple keys protected by Windows DPAPI, rename them, switch the active key and remove old ones.",
    "With search enabled, factual queries request sources. Mico retries and reports when verification fails.",
    "Expand sources for page titles and domains. More detail and Shorter retain the original question.",
    "Report follow-ups and replies to greetings use conversation context without mandatory links. Ask for sources to check external facts.",
    "PC Doctor saves readings with the report. Repeat older checks that only recorded a completion message.",
    "Headings, emphasis and math notation now render in replies and result cards.",
    "Documents supports detailed reports, consistent slide styling and DOCX, PPTX and XLSX export. Empty model responses are retried.",
    "My Day summarizes app use. Time Machine lets you pick a date, search and save window and folder snapshots.",
    "Knowledge Base shows progress and reasons for skipped files. Reindex after changes.",
    "Agent screen and input permissions are separate. Persistent access can be revoked.",
    "The 2812 catalogue has 17 Windows tools and Phone, which opens iPhone over Wi-Fi settings for private testing. iPhone connection remains in private testing; the legacy Companion reader still opens old JSON exports."
  ]
},
    { version: 2712, date: "2026-12-17", preview: true,
      ru: [
        "Mico AI (Compact ↔ Studio): единое безрамочное окно с плавным переключением между компактной панелью и широкой студией, сайдбаром чатов, палитрой команд Ctrl+K и кнопкой «Копировать код».",
        "Живой голосовой режим (SaluteSpeech): 6 выразительных голосов (Орион, Атлас, Нова, Лира, Аврора, Вега), живые субтитры, светящаяся аудио-обводка вокруг Mico, синхронизация губ и отклик на обращение «Мико».",
        "GigaChat-4 + уровни рассуждения и умный веб-поиск: выбор глубины рассуждений (Быстро / Лёгкое / Глубокое / Максимум) и умный веб-поиск, который не тормозит обычные ответы (мгновенный SSE-стриминг).",
        "Новые инструменты на каждый день: Mico Captions (Alt+C, живые субтитры и перевод RU/EN + Конспект), Mico Lens 2.0 (Alt+M, локальный OCR + опциональный Vision), Mico Inline (Alt+W, меню у курсора в любом окне), Mico Clip (Alt+V, умный буфер на 30 записей), Mico Drop 2.0 и Машина времени 2.0.",
        "Турбо-оптимизация для ПК с 4–8 ГБ ОЗУ: O(1)-кэш Markdown при стриминге, адаптивный FPS, ограничение V8-кучи и кэша SQLite, нулевая фоновая нагрузка в скрытом состоянии и исправление выхода/сворачивания в трей."
      ],
      en: [
        "Mico AI (Compact ↔ Studio): one frameless window switching smoothly between a compact side panel and a full studio with sidebar, Ctrl+K command palette, and one-click Copy Code.",
        "Live Voice Mode (SaluteSpeech): 6 expressive voices (Orion, Atlas, Nova, Lyra, Aurora, Vega), live subtitles, luminous audio-reactive outline around Mico, real-time lip-sync and wake-word response.",
        "GigaChat-4 with reasoning levels & smart web search: choose Instant / Low / Medium / High reasoning plus smart web search that keeps everyday chat & code on ultra-fast SSE streaming.",
        "Everyday Windows superpowers: Mico Captions (Alt+C live subtitles + summary), Mico Lens 2.0 (Alt+M local OCR + optional Vision), Mico Inline (Alt+W cursor menu in any app), Mico Clip (Alt+V smart 30-item clipboard), Mico Drop 2.0 and Time Machine 2.0.",
        "Turbo optimization for 4–8 GB RAM PCs: O(1) streaming Markdown cache, adaptive FPS, bounded V8 heap & SQLite cache, zero idle background CPU, and clean exit / tray behavior."
      ]
    },
    { version: 2612, date: "2026-12-11",
      ru: [
        "Mico Lens прямо в чате: нажмите Alt+Shift+L и обведите любую область экрана — встроенный локальный двуязычный Windows OCR (RU + EN) мгновенно читает текст и открывает интерактивную карточку прямо в чате Mico с режимами Объяснить, Перевести, Текст и Решить.",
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
        "Карточка PC Doctor прямо в чате: Скажите «проверь мой ПК» — процессор, память, диски и советы появятся наглядной карточкой прямо в переписке, ничего не меняя в системе.",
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
