from ..messages.direct_remote_id import DirectRemoteIdMessage


class GbBasicMessage(DirectRemoteIdMessage):
    """
    Chinese GB standard (GB 42590-2023 / GB 46750-2025) basic identity information.

    Contains all mandatory and optional identity fields from a single
    GB Remote ID data packet.
    """
    # Mandatory fields
    unique_id: str = ""                 # 001: 唯一产品识别码 (20 bytes ASCII)
    registration_flag: str = ""         # 002: 实名登记标志 (8 bytes ASCII)
    ua_category_gb: int = 0             # 004: 民用无人驾驶航空器分类
    station_location_type: int = 0      # 005: 遥控站位置类型
    station_latitude: float = 0.0       # 006: 遥控站纬度
    station_longitude: float = 0.0      # 006: 遥控站经度
    station_altitude: float = 0.0       # 007: 遥控站高度 (m)

    # Position fields
    ua_latitude: float = 0.0            # 008: 无人机纬度
    ua_longitude: float = 0.0           # 008: 无人机经度
    track_angle: float = 0.0            # 009: 航迹角 (degrees)
    ground_speed: float = 0.0           # 010: 地速 (m/s)

    # Height fields
    relative_height: float = 0.0        # 011: 相对高度 (m)
    vertical_speed: float = 0.0         # 012: 垂直速度 (m/s)
    geodetic_altitude: float = 0.0      # 013: 大地高度 (m)
    barometric_altitude: float = 0.0    # 014: 气压高度 (m)

    # Status and accuracy fields
    operational_status: int = 0         # 015: 运行状态
    coordinate_system: int = 0          # 016: 坐标系类型
    horizontal_accuracy: int = 0        # 017: 水平精度
    vertical_accuracy: int = 0          # 018: 垂直精度
    speed_accuracy: int = 0             # 019: 速度精度
    timestamp_ms: int = 0               # 020: 时间戳 (ms)
    timestamp_accuracy: int = 0         # 021: 时间戳精度

    # Optional fields
    operation_category: int = 0         # 003: 运行类别 (optional)

    # Fields presence flags (which fields are included)
    field_flags: int = 0                # Raw field presence bitmask

    def __init__(self):
        super().__init__(message_type=0xFF, version=0x1)
