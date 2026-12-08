# Local Business AI

Локальная рабочая платформа для малого бизнеса: база знаний, FAQ-ответы с цитатами, ответы на отзывы, ближайшие записи и простая аналитика. Данные сохраняются в SQLite и не отправляются наружу. Сообщения только подготавливаются — внешняя отправка не выполняется.

## Запуск

### Windows: двойной щелчок

Запустите `start_local_business_ai.bat` двойным щелчком. Launcher:

1. проверит наличие Python 3;
2. создаст `.venv`, если его ещё нет;
3. проверит и при необходимости установит зависимости из `requirements.txt`;
4. запустит приложение на свободном loopback-порту (сначала `127.0.0.1:8000`), дождётся `/api/health` именно этого процесса и откроет браузер на выбранном порту.

Если Python отсутствует, будет показана ссылка на установщик. Если установка зависимостей не удалась, launcher сообщит о проблеме с интернетом. Если порт 8000 уже занят, launcher выберет другой свободный порт и не будет подключаться к чужому серверу. Он не ищет и не завершает чужие процессы.

### Вручную

```bash
python -m venv .venv
# Windows
.venv\\Scripts\\activate
# macOS/Linux
# source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Откройте <http://127.0.0.1:8000>. `python app.py` остаётся прямым способом запуска приложения.

## Что реализовано

- Knowledge Base: текстовые источники, SQLite FTS5-индексы, поиск, удаление, CSV import/export.
- FAQ: CRUD, поиск по локальным FAQ и источникам знаний, citations, честный ответ при отсутствии evidence, CSV import/export.
- Reviews: CRUD/import, автоматическая классификация gratitude/apology/neutral, детерминированная генерация и сохранение ответа.
- Customers и appointments: CRUD/import/export, ближайшие записи, персонализированные reminders, сохранение статуса `ready` без отправки.
- Analytics: KPI, статусы записей, оценка выручки, tone counts, число FAQ-запросов.
- Responsive vanilla HTML/CSS/JS workbench с вкладками Overview, Knowledge Base, FAQ Assistant, Reviews и Reminders.

## Хранилище и настройки

По умолчанию база создаётся в `data/business.sqlite3`. Можно указать другой путь:

```bash
# Windows PowerShell
$env:BUSINESS_DB = "C:\path\business.sqlite3"
python app.py
```

Ollama необязателен. Платформа принимает только loopback URL без credentials и не следует redirects:

```bash
# Optional
$env:OLLAMA_URL = "http://127.0.0.1:11434"
$env:OLLAMA_MODEL = "llama3.2:3b"
python app.py
```

Даже если Ollama недоступна, FAQ, review replies и reminders работают через локальные правила и шаблоны. `DISABLE_OLLAMA=1` полностью отключает адаптер.

## CSV форматы

UTF-8 CSV с заголовками. Валидные строки импортируются, ошибочные сохраняются в отчёте с номером строки и причинами.

- `knowledge`: `title,content,source_type`
- `faqs`: `question,answer,category,active`
- `customers`: `name,phone,email,notes,consent`
- `appointments`: `customer_id,customer_name,service,starts_at,duration,price,status,notes` (`starts_at` — ISO 8601)
- `reviews`: `author,rating,body,reply_tone`

Импорт ограничен 2000 строками за запрос. Импорт не удаляет существующие записи.

## Тесты

```bash
python -m pytest -q
python -m compileall -q .
```

Тесты покрывают persistence/CRUD, смешанные CSV-строки, локальный FAQ search и no-evidence, все тона отзывов, reminders, Ollama fallback, API routes и полный integration workflow.
