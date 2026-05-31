from .base import ParsingStrategy
from ..messages.self_id import SelfIdMessage

class SelfIdParsingStrategy(ParsingStrategy):
    def parse(self, payload: bytes) -> SelfIdMessage:
        if len(payload) < 2:
            raise ValueError(f"SelfId payload too short: {len(payload)} bytes (need >= 2)")

        description_type = payload[0]
        description = payload[1:].decode('ascii', errors='replace').rstrip('\x00').strip()

        return SelfIdMessage(description_type, description)