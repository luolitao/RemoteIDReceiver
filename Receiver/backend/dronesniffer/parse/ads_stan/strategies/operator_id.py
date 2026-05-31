from .base import ParsingStrategy
from ..messages.operator_id import OperatorIdMessage
class OperatorIdParsingStrategy(ParsingStrategy):
    def parse(self, payload: bytes) -> OperatorIdMessage:
        if len(payload) < 2:
            raise ValueError(f"OperatorId payload too short: {len(payload)} bytes (need >= 2)")
        id_type = payload[0]
        id_number = payload[1:].decode('ascii', errors='replace').rstrip('\x00').strip()
        return OperatorIdMessage(id_type, id_number)
