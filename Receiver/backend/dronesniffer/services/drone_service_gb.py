from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta, timezone
from .drone_service import DroneService
from spoofing_detection import is_spoofed
from models.direct_remote_id import (
    GbIdentityMessage,
    GbLocationMessage
)
from models.dtomodels import DroneDto, Position, MinimalDroneDto, FlightPathPointDto
import logging

LOG = logging.getLogger(__name__)


class DroneServiceGb(DroneService):
    """Service for handling Chinese GB standard drone-related operations."""

    def __init__(self, db_engine):
        self.db_engine = db_engine

    def get_all_drone_senders(self) -> List[MinimalDroneDto]:
        with Session(self.db_engine) as session:
            subquery = session.query(
                GbLocationMessage.sender_id,
                GbLocationMessage.latitude,
                GbLocationMessage.longitude,
                GbLocationMessage.received_at
            ).order_by(GbLocationMessage.received_at.desc()).subquery()

            latest_locations = session.query(
                subquery.c.sender_id,
                subquery.c.latitude,
                subquery.c.longitude
            ).group_by(subquery.c.sender_id).all()

            return [
                MinimalDroneDto(
                    sender_id=msg[0],
                    position=Position(default=True, lat=msg[1], lng=msg[2])
                )
                for msg in latest_locations
            ]

    def get_active_drone_senders(self) -> List[MinimalDroneDto]:
        time_threshold = datetime.now(timezone.utc) - self._active_drone_max_age

        with Session(self.db_engine) as session:
            subquery = session.query(
                GbLocationMessage.sender_id,
                GbLocationMessage.latitude,
                GbLocationMessage.longitude,
                GbLocationMessage.received_at
            ).filter(GbLocationMessage.received_at > time_threshold)\
             .order_by(GbLocationMessage.received_at.desc()).subquery()

            latest_locations = session.query(
                subquery.c.sender_id,
                subquery.c.latitude,
                subquery.c.longitude
            ).group_by(subquery.c.sender_id).all()

            return [
                MinimalDroneDto(
                    sender_id=msg[0],
                    position=Position(default=True, lat=msg[1], lng=msg[2])
                )
                for msg in latest_locations
            ]

    def get_drone_state(self, sender_id: str) -> DroneDto:
        with Session(self.db_engine) as session:
            identity = session.query(GbIdentityMessage)\
                .filter(GbIdentityMessage.sender_id == sender_id)\
                .order_by(GbIdentityMessage.received_at.desc()).first()

            location = session.query(GbLocationMessage)\
                .filter(GbLocationMessage.sender_id == sender_id)\
                .order_by(GbLocationMessage.received_at.desc()).first()

            first_location = session.query(GbLocationMessage)\
                .filter(GbLocationMessage.sender_id == sender_id)\
                .order_by(GbLocationMessage.received_at.asc()).first()

        drone_position = Position(default=True, lat=location.latitude, lng=location.longitude) if location else None
        pilot_position = Position(
            default=True,
            lat=identity.station_latitude,
            lng=identity.station_longitude
        ) if identity and identity.station_latitude and identity.station_longitude else None

        return DroneDto(
            sender_id=location.sender_id if location else sender_id,
            serial_number=identity.unique_id if identity else f"GB-{sender_id}",
            position=drone_position,
            pilot_position=pilot_position,
            home_position=Position(
                default=True,
                lat=first_location.latitude,
                lng=first_location.longitude
            ) if first_location else None,
            rotation=location.track_angle if location else None,
            altitude=int(location.geodetic_altitude) if location and location.geodetic_altitude is not None else None,
            height=int(location.relative_height) if location and location.relative_height is not None else None,
            x_speed=location.ground_speed if location else None,
            y_speed=location.vertical_speed if location else None,
            z_speed=None,
            spoofed=is_spoofed(drone_position, pilot_position) if drone_position and pilot_position else None,
            flight_purpose=None,
            operator_id=None,
            ua_type=identity.ua_category_gb if identity else None,
        )

    def get_drone_flight_start_times(self, sender_id: str, activity_offset: timedelta) -> List[datetime]:
        with Session(self.db_engine) as session:
            query = session.query(GbLocationMessage)\
                .filter(GbLocationMessage.sender_id == sender_id)\
                .order_by(GbLocationMessage.received_at.asc())

            flight_start_times = []
            latest_timestamp = None

            for drone in query:
                if latest_timestamp is None or drone.received_at > latest_timestamp + activity_offset:
                    latest_timestamp = drone.received_at
                    flight_start_times.append(latest_timestamp)

            return flight_start_times

    def get_flight_history(self, sender_id: str, flight: datetime, activity_offset: timedelta) -> List[FlightPathPointDto]:
        with Session(self.db_engine) as session:
            query = session.query(GbLocationMessage)\
                .filter(GbLocationMessage.sender_id == sender_id)\
                .filter(GbLocationMessage.received_at >= flight)\
                .order_by(GbLocationMessage.received_at.asc())

            latest_timestamp = None
            path = []

            for drone in query:
                if latest_timestamp is None:
                    latest_timestamp = drone.received_at

                if drone.received_at > latest_timestamp + activity_offset:
                    break

                path.append(FlightPathPointDto(
                    timestamp=drone.received_at,
                    position=Position(default=True, lat=drone.latitude, lng=drone.longitude),
                    altitude=drone.geodetic_altitude
                ))

            return path

    def exists(self, sender_id: str) -> bool:
        with Session(self.db_engine) as session:
            exists = session.query(GbIdentityMessage)\
                .filter(GbIdentityMessage.sender_id == sender_id).first() is not None
        return exists
