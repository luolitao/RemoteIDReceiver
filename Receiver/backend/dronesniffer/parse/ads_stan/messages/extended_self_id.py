from dataclasses import dataclass
from .direct_remote_id import DirectRemoteIdMessage


@dataclass
class ExtendedSelfIdMessage(DirectRemoteIdMessage):
    """
    Extended Self-ID message (ASTM F3411 message type 0x8).

    This message provides extended identification information for the UA,
    including a textual description (up to 22 bytes) and a description type.
    """

    # Description type
    #  0: Text description
    #  1-200: Reserved
    #  201-255: Available for private use
    description_type: int

    # Description text (up to 22 characters)
    description: str

    def __post_init__(self):
        """Initialize the parent class after dataclass initialization."""
        super().__init__(message_type=0x8, version=0x0)
