"""
Chinese GB standard (GB 42590-2023 / GB 46750-2025) Remote ID parsing strategy.

The GB standard uses a different message format from ASTM F3411, even though
both use the same OUI (FA:0B:BC). The distinguishing factor is the Vend Type
field: GB uses 0x0D while ASTM does not have this field.

GB Message Format (after OUI, in Vendor Specific info field):
  Byte 0:    Vend Type (0x0D)
  Byte 1:    Message Counter (0-255, wraps around)
  Byte 2:    Data Type (0xFF)
  Byte 3:    Version (bits 0-2: 001, bits 3-7: version number)
  Byte 4:    Data Length (1-200, length of data content items)
  Bytes 5+:  Data Identifier (variable, 3+N bytes, bitmask of present fields)
  Remainder: Data Content Items (variable length, ordered by field number)
"""

import struct
from .base import ParsingStrategy
from ..messages.gb_basic import GbBasicMessage


# GB field definitions: (field_number, name, byte_size, decode_func)
# Ordered by the bit position in the data identifier bitmask
_GB_FIELDS = [
    # Byte 1 of data identifier
    (1,  "unique_id",              20, "decode_ascii_fixed"),
    (2,  "registration_flag",      8,  "decode_ascii_fixed"),
    (3,  "operation_category",     1,  "decode_uint8"),
    (4,  "ua_category_gb",         1,  "decode_uint8"),
    (5,  "station_location_type",  1,  "decode_uint8"),
    (6,  "station_position",       8,  "decode_position"),  # lat(4) + lng(4)
    (7,  "station_altitude",       2,  "decode_altitude"),
    # Byte 2 of data identifier
    (8,  "ua_position",            8,  "decode_position"),
    (9,  "track_angle",            2,  "decode_track_angle"),
    (10, "ground_speed",           2,  "decode_speed"),
    (11, "relative_height",        2,  "decode_altitude_relative"),
    (12, "vertical_speed",         1,  "decode_vertical_speed"),
    (13, "geodetic_altitude",      2,  "decode_altitude"),
    (14, "barometric_altitude",    2,  "decode_altitude"),
    # Byte 3 of data identifier
    (15, "operational_status",     1,  "decode_uint8"),
    (16, "coordinate_system",      1,  "decode_uint8"),
    (17, "horizontal_accuracy",    1,  "decode_uint8"),
    (18, "vertical_accuracy",      1,  "decode_uint8"),
    (19, "speed_accuracy",         1,  "decode_uint8"),
    (20, "timestamp_ms",           6,  "decode_timestamp"),
    (21, "timestamp_accuracy",     1,  "decode_uint8"),
]


def _decode_ascii_fixed(data: bytes) -> str:
    """Decode fixed-length ASCII string, strip NULL padding."""
    return data.decode('ascii', errors='replace').rstrip('\x00').strip()


def _decode_uint8(data: bytes) -> int:
    return data[0]


def _decode_position(data: bytes) -> tuple:
    """Decode lat/lng position: 4 bytes each, little-endian, value * 10^7.
    0xFFFFFFFF means unknown/unavailable."""
    lat_raw = struct.unpack('<i', data[0:4])[0]
    lng_raw = struct.unpack('<i', data[4:8])[0]
    # 0xFFFFFFFF as signed int32 is -1
    lat = lat_raw / 1e7 if lat_raw != -1 else None
    lng = lng_raw / 1e7 if lng_raw != -1 else None
    return (lat, lng)


def _decode_altitude(data: bytes) -> float:
    """Decode altitude: 2 bytes little-endian, (value + 1000) * 2, resolution 0.5m.
    Returns None if value is 0 (unknown/unavailable)."""
    raw = struct.unpack('<H', data[0:2])[0]
    if raw == 0:
        return None
    return (raw / 2.0) - 1000.0


def _decode_altitude_relative(data: bytes) -> float:
    """Decode relative height: 2 bytes little-endian, (value + 9000) * 2, resolution 0.5m.
    Returns None if value is 0 (unknown/unavailable)."""
    raw = struct.unpack('<H', data[0:2])[0]
    if raw == 0:
        return None
    return (raw / 2.0) - 9000.0


def _decode_track_angle(data: bytes) -> float:
    """Decode track angle: 2 bytes little-endian, value * 10, resolution 0.1 deg.
    Returns None if 0xFFFF."""
    raw = struct.unpack('<H', data[0:2])[0]
    if raw == 0xFFFF:
        return None
    return raw / 10.0


def _decode_speed(data: bytes) -> float:
    """Decode ground speed: 2 bytes little-endian, value * 10, resolution 0.1 m/s.
    Returns None if 0xFFFF."""
    raw = struct.unpack('<H', data[0:2])[0]
    if raw == 0xFFFF:
        return None
    return raw / 10.0


def _decode_vertical_speed(data: bytes) -> float:
    """Decode vertical speed: 1 byte. Bit 7 = direction (0=up, 1=down).
    Bits 0-6: value * 2, resolution 0.5 m/s. Returns None if 0xFF."""
    raw = data[0]
    if raw == 0xFF:
        return None
    direction = -1 if (raw & 0x80) else 1
    value = (raw & 0x7F) / 2.0
    return direction * value


def _decode_timestamp(data: bytes) -> int:
    """Decode Unix timestamp in milliseconds: 6 bytes little-endian."""
    # Pad to 8 bytes for unpacking
    raw = data[0:6] + b'\x00\x00'
    ts = struct.unpack('<Q', raw)[0]
    return ts if ts != 0 else None


# Decoder dispatch table
_DECODERS = {
    "decode_ascii_fixed":      _decode_ascii_fixed,
    "decode_uint8":            _decode_uint8,
    "decode_position":         _decode_position,
    "decode_altitude":         _decode_altitude,
    "decode_altitude_relative": _decode_altitude_relative,
    "decode_track_angle":      _decode_track_angle,
    "decode_speed":            _decode_speed,
    "decode_vertical_speed":   _decode_vertical_speed,
    "decode_timestamp":        _decode_timestamp,
}


class GbMessageParsingStrategy(ParsingStrategy):
    """Parse a Chinese GB standard Remote ID message."""

    def parse(self, payload: bytes) -> GbBasicMessage:
        """
        Parse a GB Remote ID message.

        Args:
            payload: Raw message bytes (Vend Type + Message Counter + data).

        Returns:
            GbBasicMessage with all parsed fields.
        """
        message = GbBasicMessage()

        # payload[0] = Vend Type (0x0D), already verified by caller
        # payload[1] = Message Counter (ignored for now)
        data = payload[2:]  # Skip Vend Type + Message Counter

        if len(data) < 5:
            return message  # Too short, return empty message

        data_type = data[0]      # Should be 0xFF
        version_byte = data[1]   # Bits 0-2: 001, bits 3-7: version
        data_length = data[2]    # Length of data content items

        message.version = (version_byte >> 3) & 0x1F

        # Parse data identifier (bitmask of present fields)
        # Read up to 3 bytes (or more if extension flag is set)
        field_flags_bytes = []
        pos = 3
        while pos < len(data):
            b = data[pos]
            field_flags_bytes.append(b)
            pos += 1
            if not (b & 0x01):  # Extension flag: bit 0 = 1 means continue
                break

        # Build the full bitmask (MSB of byte 0 = field 1)
        field_flags = 0
        for b in field_flags_bytes:
            field_flags = (field_flags << 7) | (b >> 1)  # Skip extension bit

        message.field_flags = field_flags

        # Parse data content items in order
        data_content = data[pos:pos + data_length]

        offset = 0
        for field_num, field_name, size, decoder_name in _GB_FIELDS:
            # Check if this field is present in the bitmask
            # Field numbers are 1-indexed, bit position from MSB
            # field_flags is built MSB-first from each byte's bits 7-1
            bit_pos = len(field_flags_bytes) * 7 - field_num
            if bit_pos < 0:
                continue
            if not (field_flags >> bit_pos) & 1:
                continue

            if offset + size > len(data_content):
                break

            raw = data_content[offset:offset + size]
            decoder = _DECODERS.get(decoder_name)
            if decoder:
                value = decoder(raw)
                # Handle special fields that produce tuples
                if field_name == "station_position":
                    if value[0] is not None:
                        message.station_latitude = value[0]
                    if value[1] is not None:
                        message.station_longitude = value[1]
                elif field_name == "ua_position":
                    if value[0] is not None:
                        message.ua_latitude = value[0]
                    if value[1] is not None:
                        message.ua_longitude = value[1]
                elif value is not None:
                    setattr(message, field_name, value)

            offset += size

        return message
