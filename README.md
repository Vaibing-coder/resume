# Portfolio Showcase

Коллекция локальных веб-проектов и прикладных прототипов из репозитория [`Vaibing-coder/resume`](https://github.com/Vaibing-coder/resume). Репозиторий объединяет автономные HTML/CSS/JavaScript-страницы и два локальных FastAPI-приложения с SQLite. Каждый проект находится в отдельной директории `projects/`.

> README описывает состояние репозитория на момент изучения. Возможности, которые требуют внешнего сервиса или отдельной конфигурации, явно отмечены ниже.

## Содержание репозитория

| Проект | Что это | Технологии и запуск |
| --- | --- | --- |
| [`local-business-ai`](projects/local-business-ai) | Локальная рабочая платформа для малого бизнеса: база знаний, FAQ с цитатами, ответы на отзывы, клиенты, записи, напоминания и аналитика | Python, FastAPI, SQLite, vanilla HTML/CSS/JavaScript; `start_local_business_ai.bat` или `python app.py` |
| [`local-knowledge-base`](projects/local-knowledge-base) | Локальная база знаний для загрузки текстовых и кодовых файлов, полнотекстового поиска и ответов с выдержками из источников | Python, FastAPI, SQLite FTS5, vanilla HTML/CSS/JavaScript; `python app.py` |
| [`ai-project`](projects/ai-project/index.html) | Браузерный интерфейс «Смысл» для получения краткой сводки текста через OpenAI API | Один HTML-файл, CSS и JavaScript внутри страницы; запускается как статическая страница |
| [`onecof3-site`](projects/onecof3-site) | Сайт кофейни с меню, профилем, корзиной, страницей оформления заказа и адаптивной навигацией | Статический HTML/CSS/JavaScript; отдельный Node.js-сервер для серверных маршрутов |
| [`pagesite`](projects/pagesite) | Самостоятельная статическая страница с интерактивным JavaScript | HTML, CSS, JavaScript |
| [`portfolio-project-1`](projects/portfolio-project-1) | Лендинг барбершопа «Север»: услуги, цены, мастера, отзывы и блок записи | Один статический HTML-файл со стилями и скриптами |
| [`portfolio-project-2`](projects/portfolio-project-2) | Портфолио локальных проектов с переходами к страницам OneCof3, барбершопа и клинингового сервиса | Статические HTML-страницы |

## Быстрый старт

### `local-business-ai`

Windows-вариант с автоматической подготовкой окружения:

```bat
cd projects\local-business-ai
start_local_business_ai.bat
```

Ручной запуск:

```bash
cd projects/local-business-ai
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Откройте <http://127.0.0.1:8000>. Launcher проверяет Python, создаёт виртуальное окружение, устанавливает зависимости и выбирает свободный loopback-порт, если `8000` занят.

#### Возможности

- хранение текстовых источников в SQLite и поиск по ним через FTS5;
- CRUD, поиск, импорт и экспорт CSV для базы знаний и FAQ;
- ответы на FAQ с цитатами и честный ответ при отсутствии найденных источников;
- импорт отзывов, их классификация по тону и подготовка ответа;
- клиенты и записи: CRUD, импорт/экспорт, список ближайших записей;
- подготовка персональных напоминаний без внешней отправки сообщений;
- сводная аналитика: KPI, статусы записей, оценка выручки, тона отзывов и число FAQ-запросов;
- адаптивный интерфейс с вкладками Overview, Knowledge Base, FAQ Assistant, Reviews и Reminders.

Ollama является необязательной локальной интеграцией. Без неё приложение использует детерминированные правила и шаблоны:

```powershell
$env:OLLAMA_URL = "http://127.0.0.1:11434"
$env:OLLAMA_MODEL = "llama3.2:3b"
python app.py
```

`DISABLE_OLLAMA=1` отключает адаптер. URL Ollama должен указывать на loopback и не содержать учётных данных. База по умолчанию создаётся в `projects/local-business-ai/data/business.sqlite3`; путь можно изменить через `BUSINESS_DB`.

### `local-knowledge-base`

```bash
cd projects/local-knowledge-base
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Откройте <http://127.0.0.1:8000>. Приложение:

- принимает UTF-8-файлы распространённых текстовых и кодовых форматов (`.txt`, `.md`, `.py`, `.js`, `.ts`, `.html`, `.css`, `.json`, `.yaml`, `.sql`, `.java`, `.go`, `.rs`, `.vue` и другие поддерживаемые расширения);
- ограничивает размер одного файла 5 МБ;
- обновляет существующую запись при повторном импорте файла с тем же именем;
- индексирует содержимое в SQLite FTS5 и возвращает выдержки с диапазонами строк;
- поддерживает удаление документов, поиск и детерминированные ответы с цитатами;
- может использовать Ollama только при явном включении через `OLLAMA_ENABLED=1` и доступности локального endpoint.

База по умолчанию хранится в `data/knowledge.sqlite3`. Для другого пути используйте `KNOWLEDGE_DB_PATH`.

### Статические сайты

Статические страницы можно открыть напрямую в браузере, но для корректной работы `localStorage`, маршрутизации и OAuth-потоков лучше использовать локальный HTTP-сервер из каталога нужного проекта. Например, для OneCof3:

```bash
cd projects/onecof3-site
python -m http.server 8000
```

Для просмотра каталога-портфолио `portfolio-project-2` запускайте сервер из `projects/portfolio-project-2` и откройте `/portfolio.html`. Однофайловый суммаризатор `ai-project` находится в `projects/ai-project/index.html`.

Для `onecof3-site` также предусмотрен Node.js 18+ сервер без npm-зависимостей:

```bash
cd projects/onecof3-site
node backend/server.js
```

Сервер использует порт `8787` по умолчанию. Статическая часть OneCof3 сохраняет корзину в `localStorage`, связывает `index.html` и `cart.html`, собирает данные заказа и отправляет заказ на `/api/orders` только при подключённом серверном интеграционном слое. В текущем примере endpoint намеренно возвращает `503`.

`onecof3-site` содержит интеграцию Supabase Auth для браузерной аутентификации и пример серверных адаптеров Google Sheets. Секреты должны храниться только в серверном хранилище окружения; `.env.example` содержит имена переменных без значений. Не размещайте ключи OAuth, session secret, service-role key или секрет webhook в HTML, JavaScript или публичном репозитории.

`ai-project` требует собственного ключа OpenAI API: пользователь вводит его в браузере, а текст и ключ отправляются напрямую в OpenAI API. Это демонстрационная схема с небезопасным хранением учётных данных: ключ сохраняется в `localStorage` и может быть прочитан другим скриптом того же origin или профилем браузера. Не используйте такую страницу на общем компьютере и удаляйте ключ после работы. Для production следует заменить прямой вызов на серверный proxy с секретом вне браузера либо использовать краткоживущие/ограниченные ключи без постоянного хранения. Стоимость и условия запросов определяет OpenAI.

## Тесты

Для `local-business-ai`:

```bash
cd projects/local-business-ai
python -m pytest -q
python -m compileall -q .
```

Для `local-knowledge-base`:

```bash
cd projects/local-knowledge-base
pytest -q
```

В репозитории также есть тесты Node.js для backend-сценариев `onecof3-site` (`backend/server.test.js` и `profile.test.js`).

## Структура

```text
.
├── projects/
│   ├── local-business-ai/      # FastAPI + SQLite рабочая платформа
│   ├── local-knowledge-base/   # FastAPI + SQLite FTS5 база знаний
│   ├── ai-project/             # браузерный AI-суммаризатор
│   ├── onecof3-site/           # сайт кофейни и Node.js backend
│   ├── pagesite/               # статическая страница
│   ├── portfolio-project-1/     # лендинг барбершопа
│   └── portfolio-project-2/     # каталог портфолио
└── resume/                     # пустой каталог в текущей версии репозитория
```

Каталоги `data/` предназначены для локальных SQLite-файлов и не содержат пользовательские данные в репозитории. Не добавляйте в Git `.env`, API-ключи, OAuth-секреты, базы с реальными клиентами и другие приватные данные.

## Ограничения и границы ответственности

- Проекты в `projects/` — отдельные приложения и страницы, а не единое запускаемое приложение.
- Локальное хранение и локальный fallback не означают наличие облачной синхронизации.
- `local-business-ai` подготавливает ответы и напоминания, но не отправляет их во внешние каналы.
- `onecof3-site` не принимает реальные заказы без настроенного доверенного backend-интеграционного слоя; клиентские цены нельзя считать доверенными.
- `ai-project` не предоставляет собственного backend-прокси для OpenAI API.
- Внешние провайдеры (OpenAI, Ollama, Supabase, Google Sheets) имеют собственные требования, лимиты и стоимость.
## Итог
https://github.com/Vaibing-coder/resume - Является резюме-портфолио разработчика веб-сайтов, все товары и услуги вымышлены, все совпадения случайны
Насчет заказов писать 
Gmail - claudehello888@gmail.com
Telegram - @LNDHZ1
WBchat - @internet
Спасибо что дочитали до конца)
