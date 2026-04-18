import pickle
from abc import ABC, abstractmethod
from typing import List, Dict, Any
from dataclasses import dataclass

from server.constants import Role, Message


class SessionStorage(ABC):
    @abstractmethod
    def get_messages(self, session_id: str) -> List[Message]:
        pass

    @abstractmethod
    def add_message(self, session_id: str, message: Message) -> None:
        pass


class MemorySessionStorage(SessionStorage):
    def __init__(self):
        self._sessions: Dict[str, List[Message]] = {}

    def get_messages(self, session_id: str) -> List[Message]:
        return self._sessions.get(session_id, []).copy()

    def add_message(self, session_id: str, message: Message) -> None:
        if session_id not in self._sessions:
            self._sessions[session_id] = []
        self._sessions[session_id].append(message)

    def set_messages(self, session_id: str, messages: List[Message]) -> None:
        """Replace all messages for a session."""
        self._sessions[session_id] = messages.copy()
