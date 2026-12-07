"""Settings of the app, stored as text."""

from dataclasses import dataclass

from finance_dashboard.backend.application.ports import Repository


@dataclass(frozen=True)
class Setting:
    key: str
    value: str


class Settings:
    def __init__(self, repository: Repository[Setting]) -> None:
        self._repository = repository

    def get(self, key: str) -> str | None:
        return {s.key: s.value for s in self._repository.load()}.get(key)

    def set(self, key: str, value: str) -> None:
        others = [s for s in self._repository.load() if s.key != key]
        self._repository.save([*others, Setting(key, value)])
