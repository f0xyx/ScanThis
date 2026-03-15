from abc import ABC, abstractmethod

class BaseParser(ABC):
    @abstractmethod
    def parse_definitions(self, content, file_path):
        """
        Returns a list of symbols defined in the file.
        Each symbol: {name, type, file, line, language, parent}
        """
        pass

    @abstractmethod
    def parse_calls(self, content, file_path):
        """
        Returns a list of calls made in the file.
        Each call: {caller, callee, file, line}
        """
        pass
