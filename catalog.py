"""Поиск фильмов и получение карточек из Cinemeta."""

import re
from dataclasses import dataclass
from urllib.parse import quote

import httpx


API_URL = 'https://v3-cinemeta.strem.io'
FILM_ID = re.compile(r'tt[0-9]{7,12}')


class CatalogError(Exception):
    """Каталог недоступен или вернул некорректный ответ."""


@dataclass(frozen=True)
class Film:
    film_id: str
    title: str
    year: int | None
    rating: str
    runtime: str
    genres: tuple[str, ...]
    description: str

    @classmethod
    def from_api(cls, row: dict) -> 'Film | None':
        film_id = row.get('id')
        title = row.get('name')
        if not isinstance(film_id, str) or not FILM_ID.fullmatch(film_id):
            return None
        if not isinstance(title, str) or not title.strip():
            return None
        year_value = str(row.get('releaseInfo') or row.get('year') or '')
        year = re.match(r'[0-9]{4}\b', year_value)
        genres = row.get('genres')
        return cls(
            film_id, title.strip(), int(year[0]) if year else None,
            str(row.get('imdbRating') or ''), str(row.get('runtime') or ''),
            tuple(g for g in genres if isinstance(g, str)) if isinstance(
                genres, list
            ) else (),
            str(row.get('description') or ''),
        )

    @property
    def label(self) -> str:
        return f'{self.title} ({self.year})' if self.year else self.title


def parse_search(value: str) -> tuple[str, int | None]:
    title, separator, raw_year = value.partition('|')
    title = ' '.join(title.split())
    if not 2 <= len(title) <= 100:
        raise ValueError('Введи название фильма от 2 до 100 символов.')
    if not separator:
        return title, None
    raw_year = raw_year.strip()
    if not re.fullmatch(r'[0-9]{4}', raw_year):
        raise ValueError('Укажи четырёхзначный год, например Дюна | 2021.')
    year = int(raw_year)
    if not 1870 <= year <= 2100:
        raise ValueError('Год должен быть от 1870 до 2100.')
    return title, year


class Catalog:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def _get(self, path: str) -> dict:
        try:
            response = await self.client.get(
                API_URL + path, follow_redirects=True,
            )
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                return {}
            raise CatalogError from error
        except (httpx.RequestError, ValueError) as error:
            raise CatalogError from error
        if not isinstance(data, dict):
            raise CatalogError
        return data

    async def list_films(self, title: str = '', year: int | None = None,
                         limit: int = 5, order: str = 'api') -> list[Film]:
        path = '/catalog/movie/top'
        if title:
            path += f'/search={quote(title, safe="")}'
        data = await self._get(path + '.json')
        rows = data.get('metas', [] if not data else None)
        if not isinstance(rows, list):
            raise CatalogError
        films = {}
        for row in rows:
            film = Film.from_api(row) if isinstance(row, dict) else None
            if film and (year is None or film.year == year):
                films.setdefault(film.film_id, film)
        result = list(films.values())
        if order == 'year':
            result.sort(key=lambda film: film.year or 0, reverse=True)
        return result[:limit]

    async def details(self, film_id: str) -> Film | None:
        if not FILM_ID.fullmatch(film_id):
            raise ValueError('Пример идентификатора фильма — tt0816692.')
        data = await self._get(f'/meta/movie/{film_id}.json')
        if not data or data.get('meta') is None:
            return None
        row = data['meta']
        film = Film.from_api(row) if isinstance(row, dict) else None
        if film is None or film.film_id != film_id:
            raise CatalogError
        return film
