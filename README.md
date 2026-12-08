# Каталог фильмов

Лабораторная работа № 4, вариант № 7 «Фильмы». Бот в Telegram — [@movieeeessbot](https://t.me/movieeeessbot).

## Как пользоваться

1. Открой чат с ботом и отправь `/start`.
2. Напиши название фильма, например `Интерстеллар`. Можно добавить год: `Дюна | 2021`.
3. Нажми на фильм в списке. Карточку также можно открыть командой `/movie tt0816692`.
4. Нажми «Настройки», чтобы поменять количество результатов и сортировку. Выбор сохраняется в SQLite.

Карточки загружаются из Cinemeta. Бот показывает доступные год, жанры, длительность, оценку IMDb и описание. Кнопка «Популярные» открывает подборку из каталога.

## Запуск владельцем бота

Для запуска нужен Python 3.11 или новее. Токен `@movieeeessbot` читается из локального `.env` рядом с `bot.py` или из переменной окружения `TELEGRAM_BOT_TOKEN`. Для `.env` используется такая запись:

```dotenv
TELEGRAM_BOT_TOKEN=токен_movieeeessbot
```

Команды запуска в PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe bot.py
```

Тесты запускаются командой `.\.venv\Scripts\python.exe -m unittest -v`.

## Анализ фильмов Ghibli

В `analysis/ghibli-analysis.ipynb` разобран отдельный набор из 25 фильмов Ghibli. Ноутбук строит графики и проверяет связь длительности с оценкой критиков. Исходные данные находятся в `data/ghibli-films.json`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-analysis.txt
.\.venv\Scripts\python.exe -m notebook analysis/ghibli-analysis.ipynb
```
