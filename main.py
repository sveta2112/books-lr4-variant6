"""Запуск Telegram-бота и локального режима проверки."""

import argparse
import getpass
import json
import os
import re
import sqlite3
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from books_bot import KEYBOARD, BooksBot, SettingsStore
from catalog import OpenLibraryClient

PROJECT = Path(__file__).resolve().parent
COMMANDS = [
    ("start", "Открыть меню"),
    ("title", "Поиск по названию"),
    ("author", "Поиск по автору"),
    ("isbn", "Поиск по ISBN"),
    ("settings", "Текущий размер выдачи"),
    ("limit", "Изменить размер выдачи"),
    ("cancel", "Отменить ввод"),
    ("help", "Показать примеры"),
]


class TelegramError(Exception):
    def __init__(self, status=None, delay=0):
        self.status = status
        self.delay = delay

    def message(self):
        messages = {
            401: "Telegram отклонил токен. Проверьте его в BotFather.",
            404: "Telegram не распознал токен. Проверьте его в BotFather.",
            409: "Бот уже запущен в другом окне или для него настроен вебхук.",
            429: "Telegram ограничил частоту запросов. Ожидаю перед повтором.",
        }
        return messages.get(self.status, "Ошибка связи с Telegram.")


class TelegramClient:
    def __init__(self, token):
        self.url = f"https://api.telegram.org/bot{token}/"

    def call(self, method, http_timeout=10, **data):
        request = Request(
            self.url + method, data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=http_timeout) as response:
                payload = json.load(response)
        except HTTPError as error:
            with error:
                try:
                    params = json.load(error).get("parameters", {})
                    delay = int(params.get("retry_after", 0))
                except (ValueError, TypeError, AttributeError, OSError):
                    delay = 0
            raise TelegramError(error.code, delay) from None
        except (URLError, OSError, ValueError):
            raise TelegramError from None
        if not isinstance(payload, dict):
            raise TelegramError
        if not payload.get("ok") or "result" not in payload:
            raise TelegramError(payload.get("error_code"))
        return payload["result"]


def handle_update(api, bot, update):
    message = update.get("message", {})
    chat = message.get("chat", {})
    sender = message.get("from", {})
    if chat.get("type") != "private" or not sender.get("id"):
        return
    for reply in bot.reply(sender["id"], message.get("text")):
        api.call("sendMessage", chat_id=chat["id"], text=reply,
                 link_preview_options={"is_disabled": True},
                 reply_markup={"keyboard": [[{"text": item} for item in row]
                                            for row in KEYBOARD],
                               "resize_keyboard": True})


def run_polling(api, bot):
    profile = api.call("getMe")
    api.call("setMyCommands", commands=[
        {"command": name, "description": description}
        for name, description in COMMANDS
    ], scope={"type": "all_private_chats"})
    print(f"Бот @{profile['username']} запущен. Для остановки нажмите Ctrl+C.")
    offset = 0
    while True:
        try:
            updates = api.call("getUpdates", http_timeout=35, offset=offset,
                               allowed_updates=["message"], timeout=25)
            for update in updates:
                try:
                    handle_update(api, bot, update)
                except TelegramError as error:
                    if error.status not in (400, 403):
                        raise
                offset = update["update_id"] + 1
        except TelegramError as error:
            if error.status in (401, 404, 409):
                raise
            print(error.message(), flush=True)
            time.sleep(max(3, error.delay))


def local_dialog():
    print("Локальный режим. Запросы о книгах уходят в Open Library.")
    print("Введите /exit для выхода.")
    with TemporaryDirectory() as folder:
        bot = BooksBot(OpenLibraryClient(),
                       SettingsStore(Path(folder) / "demo.sqlite3"))
        for reply in bot.reply(1, "/start"):
            print(reply)
        while True:
            try:
                text = input("\nВы > ")
            except EOFError:
                break
            if text.strip() == "/exit":
                break
            for reply in bot.reply(1, text):
                print(f"Бот > {reply}")


def main():
    parser = argparse.ArgumentParser(description="Каталог книг для Telegram")
    parser.add_argument("--local", action="store_true",
                        help="диалог без Telegram")
    args = parser.parse_args()
    try:
        if args.local:
            local_dialog()
            return 0
        token = os.environ.get("TELEGRAM_BOT_TOKEN") or getpass.getpass(
            "Токен BotFather (ввод скрыт): ")
        token = token.strip()
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
            print("Формат токена неверный. Возьмите токен у BotFather.")
            return 1
        bot = BooksBot(OpenLibraryClient(),
                       SettingsStore(PROJECT / "settings.sqlite3"))
        run_polling(TelegramClient(token), bot)
    except (EOFError, KeyboardInterrupt):
        print("\nРабота завершена.")
    except TelegramError as error:
        print(error.message())
        return 1
    except sqlite3.Error:
        print("Не удалось открыть хранилище. Проверьте доступ к папке проекта.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
