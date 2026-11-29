"""Команды бота, пользовательские настройки и форматирование ответов."""

import re
import sqlite3
from contextlib import closing

from catalog import CatalogError, normalize_isbn

DEFAULT_LIMIT = 3
LIMITS = (3, 5, 8)
MODES = {"title": "название", "author": "имя автора", "isbn": "ISBN"}
SEARCH_BUTTONS = {"По названию": "title", "По автору": "author",
                  "По ISBN": "isbn"}
SEARCH_COMMANDS = {"/title": "title", "/author": "author", "/isbn": "isbn"}
KEYBOARD = [["По названию", "По автору"], ["По ISBN", "Настройки"]]
HELP = (
    "📚 Каталог книг\n"
    "Выберите кнопку или отправьте название книги.\n\n"
    "/title Хоббит — поиск по названию\n"
    "/author Джейн Остин — поиск по автору\n"
    "/isbn 9780547928227 — поиск по ISBN\n"
    "/settings — настройки выдачи\n"
    "/cancel — отмена ввода"
)


class SettingsStore:
    def __init__(self, filename):
        self.filename = filename
        with closing(sqlite3.connect(self.filename)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    user_id INTEGER PRIMARY KEY,
                    result_limit INTEGER NOT NULL
                        CHECK (result_limit IN (3, 5, 8))
                )
            """)

    def get_limit(self, user_id):
        with closing(sqlite3.connect(self.filename)) as db:
            row = db.execute(
                "SELECT result_limit FROM settings WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return row[0] if row else DEFAULT_LIMIT

    def set_limit(self, user_id, limit):
        with closing(sqlite3.connect(self.filename)) as db, db:
            db.execute("""
                INSERT INTO settings (user_id, result_limit) VALUES (?, ?)
                ON CONFLICT (user_id) DO UPDATE
                    SET result_limit = excluded.result_limit
            """, (user_id, limit))


class BooksBot:
    def __init__(self, catalog, settings):
        self.catalog = catalog
        self.settings = settings
        self.pending = {}

    def reply(self, user_id, text):
        if not text or not text.strip():
            return ["Отправьте текст или выберите кнопку поиска."]
        try:
            return self._reply(user_id, text.strip())
        except CatalogError:
            return ["Open Library сейчас недоступна. Повторите запрос позже."]
        except sqlite3.Error:
            return ["Не удалось открыть настройки. Сообщите владельцу бота."]

    def _reply(self, user_id, text):
        if text in SEARCH_BUTTONS:
            return self._prompt(user_id, SEARCH_BUTTONS[text])
        if text == "Настройки":
            text = "/settings"
        parts = text.split(maxsplit=1)
        command = parts[0].split("@", 1)[0].lower()
        argument = parts[1] if len(parts) > 1 else ""

        if command in ("/start", "/help", "/cancel", "/settings", "/limit"):
            self.pending.pop(user_id, None)
            return [self._menu_reply(user_id, command, argument)]

        mode = SEARCH_COMMANDS.get(command)
        if mode and not argument:
            return self._prompt(user_id, mode)
        if mode is None and text.startswith("/"):
            return ["Неизвестная команда. Откройте /help."]

        if mode:
            self.pending[user_id] = mode
        else:
            mode = self.pending.get(user_id)
        query = argument if text.startswith("/") else text
        if mode is None:
            stripped = re.sub(r"[\s-]", "", query)
            isbn = re.fullmatch(r"[0-9]{9}[0-9Xx]|[0-9]{13}", stripped)
            mode = "isbn" if isbn else "title"
        return self._search(user_id, mode, query)

    def _menu_reply(self, user_id, command, argument):
        if command in ("/help", "/start"):
            return HELP
        if command == "/cancel":
            return "Ввод отменён. Выберите новый поиск."
        if command == "/settings":
            current = self.settings.get_limit(user_id)
            return (f"Книг в выдаче: {current}. "
                    "Изменить: /limit 3, /limit 5 или /limit 8.")
        if argument not in ("3", "5", "8"):
            return "Введите /limit 3, /limit 5 или /limit 8."
        limit = int(argument)
        self.settings.set_limit(user_id, limit)
        return f"Настройка сохранена. В выдаче до {limit} книг."

    def _prompt(self, user_id, mode):
        self.pending[user_id] = mode
        return [f"Введите {MODES[mode]} или нажмите /cancel."]

    def _search(self, user_id, mode, query):
        if len(query) > 150:
            return ["Сократите запрос до 150 символов."]
        if mode == "isbn":
            try:
                query = normalize_isbn(query)
            except ValueError as error:
                self.pending[user_id] = mode
                return [str(error)]

        limit = self.settings.get_limit(user_id)
        books = self.catalog.search(mode, query, limit)
        self.pending.pop(user_id, None)
        if not books:
            return ["Книги не найдены. Попробуйте другой запрос или язык."]
        cards = [book.card(i) for i, book in enumerate(books, start=1)]
        return ["\n\n".join(cards[i:i + 4]) for i in range(0, len(cards), 4)]
