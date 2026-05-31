from .base import ParsingStrategy
from ..messages.extended_self_id import ExtendedSelfIdMessage


class ExtendedSelfIdParsingStrategy(ParsingStrategy):
    """
    Parsing strategy for Extended Self-ID messages (message type 0x8).

    Payload format (ASTM F3411):
      - Byte 0: Description type (0 = text, 1-200 reserved, 201-255 private)
      - Bytes 1-22: Null-terminated ASCII text description
    """

    def parse(self, payload: bytes) -> ExtendedSelfIdMessage:
        if len(payload) < 2:
            raise ValueError(
                f"ExtendedSelfId payload too short: {len(payload)} bytes (need >= 2)"
            )

        description_type = payload[0]
        # Extract null-terminated ASCII string from remaining bytes
        description = payload[1:].decode('ascii', errors='replace').rstrip('\x00').strip()

        return ExtendedSelfIdMessage(description_type, description)
