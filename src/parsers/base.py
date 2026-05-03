from abc import ABC, abstractmethod

from src.models.transaction import Transaction


class BaseParser(ABC):
    @abstractmethod
    def parse(self) -> list[Transaction]: ...
