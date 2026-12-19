from typing import Protocol


class LanguageProvider(Protocol):
    async def generate(self, prompt: str, schema: dict) -> str: ...


class EmbeddingProvider(Protocol):
    @property
    def identity(self) -> str: ...
    async def embed(self, text: str) -> list[float]: ...
