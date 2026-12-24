const scores={code:{t:"Код и агенты",r:[["SWE-bench Verified","исправление реальных багов",9,39.7,80.82],["Terminal-Bench 2.0","работа в терминале",9,12.94,60.47],["SWE-bench Multilingual","баги на разных языках",3.33,21.6,70.67],["LiveCodeBench v6","генерация кода",57,56.2,78.77],["CoworkBench","офисные агентные задачи",null,19.76,75],["τ²-Bench","диалог с инструментами",33,68.71,66.75]]},
 math:{t:"Математика и наука",r:[["AIME 2026","олимпиадная математика",39.17,67,80.83],["IMO-AnswerBench","задачи уровня олимпиад",28.75,32,60.09],["HMMT","математический турнир",45,55,86.67],["GPQA Diamond","сложные вопросы науки",56.57,61.11,70.2],["Humanity’s Last Exam","предельно трудные вопросы",4,3.94,8.2]]},
 lang:{t:"Язык и длинный контекст",r:[["IFBench","следование инструкциям",29,43.66,50.33],["POLLUX","качество ответов на русском",63.28,74.25,79.65],["GraphWalks","связи в длинном контексте",15.16,19.99,48.02],["AA-LCR","рассуждение по длинным текстам",null,27.6,48],["StructEval","структурированный вывод",84.98,74.35,89.12],["Natural Plan","планирование",32,66.42,52.17]]},
 deep:{t:"Режим рассуждения",r:[["SWE-bench Verified","исправление реальных багов",null,64.7,80.89],["Terminal-Bench 2.0","работа в терминале",null,30.3,71.26],["BFCL v4","вызов функций",null,58.59,79.55],["τ²-Bench","диалог с инструментами",null,61.58,83.31],["CoworkBench","офисные агентные задачи",null,25,83],["GraphWalks","связи в длинном контексте",null,38,74.92],["AA-LCR","рассуждение по длинным текстам",null,25,70.33],["IMO-AnswerBench","задачи уровня олимпиад",null,73,82.69]]}
};

const examples={ru:[
 {l:"Написать маме",q:"агент, напиши мамуле привет",s:["Открываю Telegram","Нахожу чат «Мамуля»","Пишу «Привет!»"],c:"Отправить сообщение?"},
 {l:"Видео на YouTube",q:"открой на ютубе 1 видео в полном экране",s:["Открываю YouTube","Включаю первое видео","Разворачиваю на весь экран"],c:null},
 {l:"Сообщение команде",q:"агент, напиши в Discord команде, что опоздаю на 10 минут",s:["Открываю Discord","Нахожу чат команды","Пишу «Опоздаю на 10 минут»"],c:"Отправить сообщение?"},
 {l:"Поиск на Rutube",q:"агент, найди на Rutube обзор Windows 11",s:["Открываю Rutube","Ищу «обзор Windows 11»","Включаю первое видео"],c:null},
 {l:"Заполнить форму",q:"агент, заполни форму на сайте моими контактами",s:["Читаю поля формы","Нахожу имя, телефон и почту","Готовлю данные из профиля"],c:"Подставить телефон и почту?"},
 {l:"Лайк видео",q:"агент, поставь лайк последнему видео канала",s:["Открываю канал","Нахожу последнее видео","Нахожу кнопку «Нравится»"],c:"Поставить лайк?"}],
en:[
 {l:"Text Mom",q:"agent, text Mom “hi”",s:["Opening Telegram","Finding the chat “Mom”","Typing “Hi!”"],c:"Send the message?"},
 {l:"YouTube video",q:"open the first YouTube video in full screen",s:["Opening YouTube","Playing the first video","Going full screen"],c:null},
 {l:"Message the team",q:"agent, tell the team on Discord I’ll be 10 minutes late",s:["Opening Discord","Finding the team chat","Typing “Running 10 minutes late”"],c:"Send the message?"},
 {l:"Search Rutube",q:"agent, find a Windows 11 review on Rutube",s:["Opening Rutube","Searching “Windows 11 review”","Playing the first video"],c:null},
 {l:"Fill in a form",q:"agent, fill in the form on this site with my contacts",s:["Reading the form fields","Finding name, phone and email","Preparing data from your profile"],c:"Fill in phone and email?"},
 {l:"Like a video",q:"agent, like the channel’s latest video",s:["Opening the channel","Finding the latest video","Finding the “Like” button"],c:"Like the video?"}]};