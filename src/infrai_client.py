"""Small Infrai REST client shared by assignment and identity lookup."""

from __future__ import annotations

import os
import time
from typing import Any, Callable

import httpx

BASE_URL = "https://api.infrai.cc"


class InfraiError(Exception):
    """An Infrai envelope reported a business rejection."""

    def __init__(self, code: str, detail: dict[str, Any], status_code: int) -> None:
        super().__init__(detail.get("message") or code)
        self.code = code
        self.detail = detail
        self.status_code = status_code


class InfraiClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = BASE_URL,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")
        self.sleep = sleep
        self.http = httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=10.0,
            transport=transport,
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> Any:
        for attempt in range(4):
            try:
                response = self.http.request(method=method, url=path, params=params)
            except httpx.TransportError:
                if attempt == 3:
                    raise
                self.sleep(2**attempt)
                continue

            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError("Infrai returned a response without an envelope")

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if response.status_code == 429 and attempt < 3:
                    retry_after = response.headers.get("Retry-After")
                    self.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                raise InfraiError(
                    str(error.get("code") or "UNKNOWN"),
                    error,
                    response.status_code,
                )

            if response.status_code >= 500:
                response.raise_for_status()
            return envelope.get("data")

        raise RuntimeError("retry loop exhausted")

    def flag_value(self, key: str, default_value: str) -> Any:
        return self.request(
            "GET",
            f"/v1/flags/get_value/{key}",
            params={"default": default_value},
        )

    def user(self, user_id: str) -> dict[str, Any]:
        data = self.request("GET", f"/v1/auth/user/get/{user_id}")
        return data if isinstance(data, dict) else {"value": data}

    def close(self) -> None:
        self.http.close()
