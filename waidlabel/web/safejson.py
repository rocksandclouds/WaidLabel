"""Nur Inhalte annehmen, die sich auch wieder speichern und ausgeben lassen.

Python liest in JSON auch NaN, Unendlich, beliebig große Zahlen und einzelne Surrogate. Gespeichert würde damit jede
Liste, in der sie vorkommen, für alle Benutzer dauerhaft mit einem Fehler enden.
"""

import json
import math
from typing import Any, Callable, NoReturn

from fastapi import HTTPException, Request
from fastapi.routing import APIRoute

MAX_INT = 2**63 - 1


def _refuse(*_: Any) -> NoReturn:
    raise HTTPException(422, "Die Daten enthalten ungültige Zahlen oder Zeichen")


def _float(text: str) -> float:
    value = float(text)
    return value if math.isfinite(value) else _refuse()


def _int(text: str) -> int:
    # Länge zuerst: sehr lange Zahlen wandelt Python nur langsam oder gar nicht um
    if len(text) > 20 or abs(value := int(text)) > MAX_INT:
        _refuse()
    return value


def loads(data: bytes) -> Any:
    try:
        value = json.loads(data, parse_constant=_refuse, parse_float=_float, parse_int=_int)
        if b"\\ud" in data.lower():
            # Paare (Emojis) hat json schon zusammengesetzt, einzelne lassen sich nicht kodieren
            json.dumps(value, ensure_ascii=False).encode()
    except (RecursionError, UnicodeError):
        _refuse()
    return value


class SafeRequest(Request):
    async def json(self) -> Any:
        if not hasattr(self, "_json"):
            self._json = loads(await self.body())
        return self._json


class SafeRoute(APIRoute):
    """Für alle Router: `APIRouter(route_class=SafeRoute)`"""

    def get_route_handler(self) -> Callable:
        handler = super().get_route_handler()

        async def safe(request: Request):
            return await handler(SafeRequest(request.scope, request.receive))

        return safe
