from .base import ParsingStrategy
from ..messages.message_pack import MessagePack
from .basic_id import BasicIdParsingStrategy
from .location_vector import LocationVectorParsingStrategy
from .reserved import ReservedParsingStrategy
from .self_id import SelfIdParsingStrategy
from .extended_self_id import ExtendedSelfIdParsingStrategy
from .system_message import SystemMessageParsingStrategy
from .operator_id import OperatorIdParsingStrategy



class MessagePackParsingStrategy(ParsingStrategy):
    _strategies = {
        0x0: BasicIdParsingStrategy(),
        0x1: LocationVectorParsingStrategy(),
        0x2: ReservedParsingStrategy(),
        0x3: SelfIdParsingStrategy(),
        0x4: SystemMessageParsingStrategy(),
        0x5: OperatorIdParsingStrategy(),
        0x8: ExtendedSelfIdParsingStrategy(),
    }
    
    def parse(self, payload: bytes ) -> MessagePack:
        if len(payload) < 2:
            raise ValueError(f"MessagePack payload too short: {len(payload)} bytes (need >= 2)")
        n_messages = payload[1]

        messages = []
        for i in range(n_messages):
            start = 2 + i * 25
            end = 2 + (i + 1) * 25
            if end > len(payload):
                break
            message = payload[start:end]
            if len(message) < 2:
                continue
            message_type = message[0] >> 4
            strategy = self._strategies.get(message_type)
            if strategy is None:
                continue

            parsed_message = strategy.parse(message[1:])
            messages.append(parsed_message)


        return MessagePack(messages) 