import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

import httpx
from telegram import Update
from telegram.request import BaseRequest

from bot import build_application
from catalog import Catalog, CatalogError, parse_search
from settings import Settings, SettingsStore


FILMS = [
    {'id': 'tt0816692', 'name': 'Interstellar', 'releaseInfo': '2014',
     'runtime': '169 min', 'imdbRating': '8.7'},
    {'id': 'tt1160419', 'name': 'Dune', 'releaseInfo': '2021'},
    {'id': 'tt0133093', 'name': 'The Matrix', 'releaseInfo': '1999'},
]


class InputAndSettingsTests(unittest.TestCase):
    def test_title_and_optional_year(self):
        self.assertEqual(parse_search('  Дюна  | 2021 '), ('Дюна', 2021))
        self.assertEqual(parse_search(' The  Matrix '), ('The Matrix', None))

    def test_bad_input(self):
        for value in ('', 'a', 'Дюна |', 'Дюна | 20xx', 'a' * 101):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_search(value)

    def test_preferences_persist_and_are_independent(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'test.sqlite3'
            store = SettingsStore(path)
            self.assertEqual(store.get(10), Settings())
            store.set(10, limit=3)
            store.set(10, order='year')
            self.assertEqual(SettingsStore(path).get(10), Settings(3, 'year'))
            self.assertEqual(store.get(20), Settings())


class CatalogTests(unittest.IsolatedAsyncioTestCase):
    def catalog(self, handler):
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.addAsyncCleanup(client.aclose)
        return Catalog(client)

    async def test_url_filter_and_duplicates(self):
        def handler(request):
            self.assertIn('search=Дюна', unquote(request.url.path))
            return httpx.Response(200, json={'metas': [*FILMS, FILMS[1]]})

        result = await self.catalog(handler).list_films('Дюна', 2021)
        self.assertEqual([film.film_id for film in result], ['tt1160419'])

    async def test_sorting_and_limit(self):
        catalog = self.catalog(lambda _: httpx.Response(
            200, json={'metas': FILMS},
        ))
        result = await catalog.list_films(limit=2, order='year')
        self.assertEqual([film.year for film in result], [2021, 2014])

    async def test_film_details_and_missing_film(self):
        def handler(request):
            if 'tt0816692' in request.url.path:
                return httpx.Response(200, json={'meta': FILMS[0]})
            return httpx.Response(404)

        detail = await self.catalog(handler).details('tt0816692')
        self.assertEqual(detail.rating, '8.7')
        self.assertIsNone(await self.catalog(handler).details('tt1234567'))

    async def test_catalog_errors(self):
        for code, body in ((500, '{}'), (200, 'not json'), (200, '[]')):
            with self.subTest(code=code, body=body):
                catalog = self.catalog(
                    lambda _: httpx.Response(code, text=body),
                )
                with self.assertRaises(CatalogError):
                    await catalog.list_films('Dune')


class FakeTelegram(BaseRequest):
    def __init__(self):
        self.calls = []

    @property
    def read_timeout(self):
        return 5.0

    async def initialize(self):
        pass

    async def shutdown(self):
        pass

    async def do_request(self, url, method, request_data=None, **kwargs):
        route = url.rsplit('/', 1)[-1]
        parameters = request_data.parameters if request_data else {}
        self.calls.append((route, parameters))
        if route == 'getMe':
            result = {'id': 42, 'is_bot': True, 'first_name': 'Films',
                      'username': 'films_test_bot'}
        elif route in ('sendMessage', 'editMessageText'):
            result = {'message_id': 9, 'date': 1,
                      'chat': {'id': 123, 'type': 'private'},
                      'text': parameters['text']}
        else:
            result = True
        return 200, json.dumps({'ok': True, 'result': result}).encode()


class TelegramTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.api = FakeTelegram()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db_path = Path(self.folder.name) / 'test.sqlite3'
        transport = httpx.MockTransport(self.response)
        client = httpx.AsyncClient(transport=transport)
        self.addAsyncCleanup(client.aclose)
        self.app = build_application('42:test', catalog=Catalog(client),
                                     request=self.api, db_path=self.db_path)
        await self.app.initialize()
        self.addAsyncCleanup(self.app.shutdown)

    def response(self, request):
        if '/meta/' in request.url.path:
            return httpx.Response(200, json={'meta': FILMS[0]})
        if 'error' in request.url.path:
            return httpx.Response(503)
        return httpx.Response(200, json={'metas': FILMS})

    async def send(self, text):
        msg = self.message(text)
        msg['from'] = self.user
        if text.startswith('/'):
            msg['entities'] = [{'offset': 0, 'length': len(text.split()[0]),
                                'type': 'bot_command'}]
        update = Update.de_json({'update_id': 1, 'message': msg}, self.app.bot)
        await self.app.process_update(update)

    user = {'id': 123, 'is_bot': False, 'first_name': 'Test'}

    def message(self, text):
        return {'message_id': 3, 'date': 1, 'text': text,
                'chat': {'id': 123, 'type': 'private'}}

    async def press(self, callback, text):
        query = {'id': '99', 'from': self.user, 'chat_instance': 'x',
                 'message': self.message(text), 'data': callback}
        update = Update.de_json({'update_id': 2, 'callback_query': query},
                                self.app.bot)
        await self.app.process_update(update)

    async def test_search_and_movie_callback(self):
        await self.send('/start')
        self.assertIn('/settings', self.api.calls[-1][1]['text'])
        await self.press('film:tt1', 'Выбери фильм из списка.')
        self.assertIn('найти фильм по названию', self.api.calls[-1][1]['text'])
        await self.send('Интерстеллар | 2014')
        keyboard = self.api.calls[-1][1]['reply_markup']['inline_keyboard']
        self.assertEqual(keyboard[0][0]['callback_data'], 'film:tt0816692')
        await self.press('film:tt0816692', 'Выбери фильм из списка.')
        self.assertIn('IMDb — 8.7', self.api.calls[-1][1]['text'])

    async def test_settings_callback_and_error_recovery(self):
        await self.send('/settings')
        await self.press('limit:3', self.api.calls[-1][1]['text'])
        self.assertEqual(SettingsStore(self.db_path).get(123).limit, 3)
        with self.assertLogs(level='WARNING'):
            await self.send('error')
        self.assertIn('временно недоступен', self.api.calls[-1][1]['text'])
        await self.send('/top')
        self.assertIn('Выбери фильм', self.api.calls[-1][1]['text'])


if __name__ == '__main__':
    unittest.main()
