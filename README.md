# Фильмы

Лабораторная работа № 4, вариант № 7 «Фильмы». Telegram-бот использует общий каталог [Cinemeta](https://stremio.github.io/stremio-addon-sdk/protocol.html). Отдельный анализ посвящён связи длительности фильмов Ghibli с оценкой критиков.

## Запуск бота

Нужен Python 3.11 или новее. Токен выдаёт [@BotFather](https://t.me/BotFather) по команде `/newbot`. В PowerShell из папки проекта выполни команды ниже, подставив свой токен локально.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:TELEGRAM_BOT_TOKEN = Read-Host 'Токен Telegram'
.\.venv\Scripts\python.exe bot.py
```

Открой личный чат с ботом и отправь `/start`. Название можно отправить обычным сообщением или через `/search`. Для поиска с годом есть запись `Дюна | 2021`. Карточка открывается кнопкой из выдачи или командой `/movie tt0816692`. `/top` показывает популярные фильмы, `/settings` меняет размер выдачи и сортировку. Настройки сохраняются в SQLite и загружаются при следующем запуске. Карточка показывает доступные в каталоге год, жанры, длительность, оценку IMDb и описание.

## Анализ

Данные находятся в `data/ghibli-films.json`. Это снимок [Studio Ghibli API](https://ghibliapi.dev/films) от 8 декабря 2026 года. Оценки в таблице взяты из поля `rt_score` этого источника.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-analysis.txt
.\.venv\Scripts\python.exe -m notebook analysis/ghibli-analysis.ipynb
```

Ноутбук содержит очистку данных, графики и двустороннюю перестановочную проверку корреляции Спирмена. Автоматические тесты бота запускаются командой `.\.venv\Scripts\python.exe -m unittest -v`.
