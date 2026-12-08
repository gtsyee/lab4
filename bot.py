"""Точка входа Telegram-бота «Фильмы»."""

import logging
import os

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import Application, CommandHandler, ContextTypes


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text('Кинокаталог. Справка — /help.')


def build_application(token: str) -> Application:
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler(['start', 'help'], start))
    return app


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(message)s')
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    if not token:
        raise SystemExit('Задай TELEGRAM_BOT_TOKEN и повтори запуск.')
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
