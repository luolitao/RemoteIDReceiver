from dataclasses import dataclass
from typing import Optional, List
from .strategies.basic_id import BasicIdParsingStrategy
from .strategies.location_vector import LocationVectorParsingStrategy
from .strategies.reserved import ReservedParsingStrategy
from .strategies.self_id import SelfIdParsingStrategy
from .strategies.extended_self_id import ExtendedSelfIdParsingStrategy
from .strategies.system_message import SystemMessageParsingStrategy
from .strategies.operator_id import OperatorIdParsingStrategy
from .strategies.message_pack import MessagePackParsingStrategy
from .strategies.gb_message import GbMessageParsingStrategy
from .messages.direct_remote_id import DirectRemoteIdMessage
from ..parser import Parser
from ..parser import ParsedMessage

import struct
import logging

LOG = logging.getLogger(__name__)

# GB standard Vend Type: 0x0D (distinguishes Chinese GB Remote ID from ASTM)
_GB_VEND_TYPE = 0x0D


class DirectRemoteIdMessageParser(Parser):
    oui: List[str] = ["FA:0B:BC", "50:6F:9A", "90:3A:E6"]  
    
    __strategies = {
        0x0: BasicIdParsingStrategy(),
        0x1: LocationVectorParsingStrategy(),
        # 0x2: ReservedParsingStrategy(),
        0x3: SelfIdParsingStrategy(),
        0x4: SystemMessageParsingStrategy(),
        0x5: OperatorIdParsingStrategy(),
        0x8: ExtendedSelfIdParsingStrategy(),
        0xF: MessagePackParsingStrategy()
    }

    # GB standard strategy (handled separately because it uses the same OUI
    # but a different message format identified by Vend Type 0x0D)
    __gb_strategy = GbMessageParsingStrategy()

    @staticmethod
    def _is_gb_message(data: bytes) -> bool:
        """
        Check if the message is a Chinese GB standard message.
        GB messages have Vend Type 0x0D as the first byte of the
        Vendor Specific info field (after the OUI).

        Additional checks are needed because ASTM messages can also have
        their first byte as 0x0D (e.g., msg_type=0, version=13 in the header).
        GB messages are distinguished by:
          - Byte 2 == 0xFF (Data Type)
          - Byte 3 bits 0-2 == 0b001 (version low bits)
        """
        if len(data) < 4 or data[0] != _GB_VEND_TYPE:
            return False
        # data[1] = Message Counter (any value)
        # data[2] must be 0xFF (Data Type for GB Remote ID)
        if data[2] != 0xFF:
            return False
        # data[3] bits 0-2 must be 0b001 (version identifier)
        return (data[3] & 0x07) == 0x01

    @staticmethod
    def parse(data: bytes) -> DirectRemoteIdMessage:
        """
        Parse a Direct Remote ID message from a byte array.
        Supports both ASTM F3411 and Chinese GB standard formats.
        """
        # Check for Chinese GB standard format first
        if DirectRemoteIdMessageParser._is_gb_message(data):
            return DirectRemoteIdMessageParser.__gb_strategy.parse(data)

        # ASTM F3411 format
        if len(data) < 2:
            raise ValueError(f"Data too short for ASTM header: {len(data)} bytes")

        header = data[0]  # the first byte is the header
        msg_type = header >> 4  # first four bits represent the message type
        payload = data[1:]  # everything after is message type specific
        
        strategy = DirectRemoteIdMessageParser.__strategies.get(msg_type)
        if strategy is None:
            raise ValueError(f"Unknown message type: {msg_type}")
       
        """
        Legacy Message Format: 
        - On older ADS_STAN versions, messages could be concatenated together in a single payload.
        - If the payload is longer than a single message would be, convert the payload into a ADS_STAN message pack.
        """ 
        if(len(payload) > 25 and msg_type != 0xF):
            n_messages = len(payload) // 25 
            message_size = 25 # hardcoded per protocol
            n_messages = struct.pack('B', n_messages)
            message_size = struct.pack('B', message_size)
            payload =  message_size + n_messages + data
            strategy = DirectRemoteIdMessageParser.__strategies.get(0xF)

        parsed_message = strategy.parse(payload)
        return parsed_message

    @staticmethod
    def from_wifi(packet: bytes, oui: str) -> Optional[ParsedMessage]:
        """
        Parse an ASTM/ADS-STAN Remote ID message from raw vendor_spec.info bytes.

        Unlike DJI protocol, ASTM messages do NOT have an 8-byte header
        (OUI + vendor specific + version) prepended in the info field.
        The first byte of the data is directly the ASTM message header
        (msg_type in upper 4 bits, version in lower 4 bits).

        @returns
            - ParsedMessage: Parsed message, or None if parsing fails
        """
        try:
            result = DirectRemoteIdMessageParser.parse(packet)
            LOG.info(
                f"Successfully parsed ASTM message (oui={oui}, msg_type=0x{result.message_type:X}, "
                f"len={len(packet)}): {result.__class__.__name__}"
            )
            return result
        except ValueError as e:
            # ValueError from strategies means payload too short or unknown
            # message type — these are typically noise/corrupt packets
            LOG.warning(
                f"Failed to parse message (oui={oui}): {e} | "
                f"raw_hex={packet[:32].hex()} (showing first 32 bytes)"
            )
            return None
        except Exception as e:
            LOG.warning(
                f"Unexpected error parsing message (oui={oui}): {e} | "
                f"raw_hex={packet[:32].hex()} (showing first 32 bytes)"
            )
            return None


