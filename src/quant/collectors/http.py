from __future__ import annotations

from urllib.request import Request, urlopen

from quant.collectors.base import Collector


class HTTPCollector(Collector):
    def __init__(self, dataset: str, url: str, extension: str = "html") -> None:
        self.dataset = dataset
        self.url = url
        self._extension = extension

    @property
    def extension(self) -> str:
        return self._extension

    def fetch(self) -> bytes:
        request = Request(self.url, headers={"User-Agent": "quant/0.1"})
        with urlopen(request, timeout=30) as response:
            return response.read()
