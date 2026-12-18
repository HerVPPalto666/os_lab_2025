"""Операции хранилища, общие для всех четырёх способов доступа."""
from abc import ABC, abstractmethod


class Storage(ABC):
    @abstractmethod
    def write(self, name, data):
        pass

    @abstractmethod
    def read(self, name, offset=0, size=None):
        pass

    @abstractmethod
    def delete(self, name):
        pass
