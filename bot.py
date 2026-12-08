"""Точка входа Telegram-бота «Фильмы»."""

import logging
import os
import sqlite3
from pathlib import Path

import httpx
from telegram import (
    InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update,
)
from telegram.error import TelegramError
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes,
    MessageHandler, filters,
)
from telegram.request import BaseRequest

from catalog import Catalog, CatalogError, FILM_ID, parse_search
from settings import Settings, SettingsStore


MENU = ReplyKeyboardMarkup(
    [['Найти фильм', 'Популярные'], ['Настройки']], resize_keyboard=True,
)
HELP = (
    'Отправь название фильма. Для поиска по году напиши Дюна | 2021.\n\n'
    '/search Interstellar — поиск по названию\n'
    '/movie tt0816692 — карточка по IMDb ID\n'
    '/top — популярные фильмы\n'
    '/settings — настройки'
)
ORDER_LABELS = {'api': 'По умолчанию', 'year': 'Сначала новые'}
BOT_USERNAME = 'movieeeessbot'
BOT_ID = '9148328138'
TOKEN_KEY = 'TELEGRAM_BOT_TOKEN'


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(HELP, reply_markup=MENU)


async def show_films(update: Update, context: ContextTypes.DEFAULT_TYPE,
                     title: str = '', year: int | None = None) -> None:
    catalog = context.bot_data['catalog']
    settings = context.bot_data['settings'].get(update.effective_user.id)
    films = await catalog.list_films(
        title, year, settings.limit, settings.order,
    )
    if not films:
        await update.effective_message.reply_text(
            'Фильмы не найдены. Проверь название или попробуй без года.'
        )
        return
    buttons = [[InlineKeyboardButton(film.label[:64],
                                     callback_data=f'film:{film.film_id}')]
               for film in films]
    await update.effective_message.reply_text(
        'Выбери фильм из списка.', reply_markup=InlineKeyboardMarkup(buttons),
    )


async def search(update: Update, context: ContextTypes.DEFAULT_TYPE,
                 value: str) -> None:
    try:
        title, year = parse_search(value)
    except ValueError as error:
        await update.effective_message.reply_text(str(error))
        return
    await show_films(update, context, title, year)


async def search_command(update: Update,
                         context: ContextTypes.DEFAULT_TYPE) -> None:
    await search(update, context, ' '.join(context.args))


async def top(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_films(update, context)


async def show_movie(update: Update, context: ContextTypes.DEFAULT_TYPE,
                     film_id: str) -> None:
    if not FILM_ID.fullmatch(film_id):
        await update.effective_message.reply_text('Пример: /movie tt0816692.')
        return
    film = await context.bot_data['catalog'].details(film_id)
    if film is None:
        await update.effective_message.reply_text(
            'Карточка фильма не найдена.'
        )
        return
    lines = [film.label]
    if film.genres:
        lines.append('Жанры — ' + ', '.join(film.genres))
    if film.runtime:
        lines.append('Длительность — ' + film.runtime)
    if film.rating:
        lines.append('IMDb — ' + film.rating + ' / 10')
    if film.description:
        lines.append('\n' + film.description[:1500])
    link = InlineKeyboardMarkup([[
        InlineKeyboardButton('Открыть на IMDb',
                             url=f'https://www.imdb.com/title/{film.film_id}/')
    ]])
    await update.effective_message.reply_text(
        '\n'.join(lines), reply_markup=link,
    )


async def movie(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await show_movie(update, context, ' '.join(context.args).lower())


async def pick_movie(update: Update,
                     context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await show_movie(update, context, query.data.removeprefix('film:'))


def settings_view(settings: Settings) -> tuple[str, InlineKeyboardMarkup]:
    text = (f'Фильмов в выдаче — {settings.limit}\n'
            f'Сортировка — {ORDER_LABELS[settings.order]}')
    limits = [InlineKeyboardButton(str(value), callback_data=f'limit:{value}')
              for value in (3, 5, 10)]
    orders = [InlineKeyboardButton(label, callback_data=f'order:{key}')
              for key, label in ORDER_LABELS.items()]
    return text, InlineKeyboardMarkup([limits, orders])


async def show_settings(update: Update,
                        context: ContextTypes.DEFAULT_TYPE) -> None:
    store = context.bot_data['settings']
    text, keyboard = settings_view(store.get(update.effective_user.id))
    await update.effective_message.reply_text(text, reply_markup=keyboard)


async def change_settings(update: Update,
                          context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    key, value = query.data.split(':', 1)
    store = context.bot_data['settings']
    kwargs = {'limit': int(value)} if key == 'limit' else {'order': value}
    settings = store.set(update.effective_user.id, **kwargs)
    text, keyboard = settings_view(settings)
    if getattr(query.message, 'text', None) != text:
        await query.edit_message_text(text, reply_markup=keyboard)


async def handle_text(update: Update,
                      context: ContextTypes.DEFAULT_TYPE) -> None:
    value = update.effective_message.text.strip()
    if value == 'Найти фильм':
        await update.effective_message.reply_text('Введи название фильма.')
    elif value == 'Популярные':
        await top(update, context)
    elif value == 'Настройки':
        await show_settings(update, context)
    else:
        await search(update, context, value)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    logging.warning('Ошибка обработки: %s', type(error).__name__)
    if not isinstance(update, Update) or update.effective_message is None:
        return
    message = 'Произошла ошибка. Попробуй ещё раз или вызови /help.'
    if isinstance(error, CatalogError):
        message = 'Каталог фильмов временно недоступен. Попробуй позже.'
    elif isinstance(error, sqlite3.Error):
        message = 'Не удалось обработать настройки. Попробуй позже.'
    try:
        await update.effective_message.reply_text(message)
    except TelegramError:
        logging.warning('Не удалось отправить сообщение об ошибке.')


def build_application(token: str, *, catalog: Catalog | None = None,
                      request: BaseRequest | None = None,
                      db_path: Path | None = None) -> Application:
    builder = Application.builder().token(token)
    if request is not None:
        builder.request(request)
    if catalog is None:
        client = httpx.AsyncClient(timeout=8)
        catalog = Catalog(client)

        async def shutdown(application: Application) -> None:
            await client.aclose()

        builder.post_shutdown(shutdown)
    app = builder.build()
    app.bot_data['catalog'] = catalog
    app.bot_data['settings'] = SettingsStore(
        db_path or Path(__file__).with_name('settings.sqlite3'),
    )
    private = filters.ChatType.PRIVATE
    app.add_handler(CommandHandler(['start', 'help'], start, filters=private))
    app.add_handler(CommandHandler('search', search_command, filters=private))
    app.add_handler(CommandHandler('movie', movie, filters=private))
    app.add_handler(CommandHandler('top', top, filters=private))
    app.add_handler(CommandHandler('settings', show_settings, filters=private))
    app.add_handler(CallbackQueryHandler(pick_movie, r'^film:tt[0-9]+$'))
    app.add_handler(CallbackQueryHandler(
        change_settings, r'^(limit:(3|5|10)|order:(api|year))$',
    ))
    app.add_handler(MessageHandler(
        private & filters.TEXT & ~filters.COMMAND, handle_text,
    ))
    app.add_error_handler(on_error)
    return app


def load_token(config_path: Path) -> str:
    token = os.environ.get(TOKEN_KEY, '').strip()
    if not token:
        try:
            lines = config_path.read_text(encoding='utf-8-sig').splitlines()
        except FileNotFoundError:
            lines = []
        except (OSError, UnicodeError):
            raise ValueError('Не удалось прочитать файл .env.') from None
        for line in lines:
            key, _, value = line.partition('=')
            if key.strip() == TOKEN_KEY:
                token = value.strip()
                break
    if not token:
        raise ValueError(f'Укажи токен @{BOT_USERNAME} в файле .env.')
    bot_id, _, secret = token.partition(':')
    if bot_id != BOT_ID or not secret:
        raise ValueError(f'Требуется токен бота @{BOT_USERNAME}.')
    return token


def main() -> None:
    logging.basicConfig(level=logging.WARNING,
                        format='%(levelname)s %(message)s')
    try:
        token = load_token(Path(__file__).with_name('.env'))
    except ValueError as error:
        raise SystemExit(str(error)) from None
    try:
        build_application(token).run_polling(
            allowed_updates=['message', 'callback_query'],
            bootstrap_retries=0,
        )
    except TelegramError:
        raise SystemExit(
            'Не удалось подключиться к Telegram. Проверь токен и сеть.'
        ) from None


if __name__ == '__main__':
    main()
