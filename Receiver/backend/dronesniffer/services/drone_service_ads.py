from sqlalchemy.orm import Session
from typing import List, Dict, Any
from datetime import datetime, timedelta, timezone
from .drone_service import DroneService
from spoofing_detection import is_spoofed
from models.direct_remote_id import (
    BasicIdMessage, 
    LocationMessage, 
    SystemMessage, 
    OperatorMessage,
    SelfIdMessage
)
from models.dtomodels import DroneDto, Position, MinimalDroneDto, FlightPathPointDto
import logging

class DroneServiceAds(DroneService):
    """Service for handling drone-related operations"""
    
    def __init__(self, db_enginge):
        self.db_engine = db_enginge
        
    def get_all_drone_senders(self) -> List[MinimalDroneDto]:
        """Get all known drone sender IDs. Only include senders that have at least
        a BasicIdMessage or LocationMessage — pure Operator/SelfId/System messages
        without identity or location are not considered drones."""
        with Session(self.db_engine) as session:
            drones = {}  # sender_id -> (lat, lng, received_at)

            # Only query message types that indicate an actual drone
            for model_class in [LocationMessage, BasicIdMessage]:
                results = session.query(
                    model_class.sender_id,
                    model_class.received_at
                ).order_by(model_class.received_at.desc()).all()
                for row in results:
                    sid, ts = row[0], row[1]
                    if sid not in drones or ts > drones[sid][2]:
                        drones[sid] = (None, None, ts)

            # Try to get location data for each sender
            loc_results = session.query(
                LocationMessage.sender_id,
                LocationMessage.latitude,
                LocationMessage.longitude,
            ).order_by(LocationMessage.received_at.desc()).all()
            for row in loc_results:
                sid, lat, lng = row[0], row[1], row[2]
                if sid in drones:
                    drones[sid] = (lat, lng, drones[sid][2])

            result = []
            for sender_id, (lat, lng, _) in drones.items():
                # Only include drones that actually have a known position.
                # A sender with only BasicIdMessage (no LocationMessage) is not useful
                # to the frontend — it can't be shown on the map.
                if lat is not None and lng is not None:
                    result.append(MinimalDroneDto(sender_id=sender_id, position=Position(default=True, lat=lat, lng=lng)))
            return result

    def get_active_drone_senders(self) -> List[MinimalDroneDto]:
        """Get active drone sender IDs (recently seen). Only include senders that have both
        a LocationMessage (for position) AND are real drones (have BasicIdMessage or LocationMessage).
        Pure Operator/SelfId/System messages without identity or location are not considered drones.
        Senders with only BasicIdMessage but no LocationMessage are also excluded — they can't be
        displayed on the map."""
        time_threshold = datetime.now(timezone.utc) - self._active_drone_max_age

        with Session(self.db_engine) as session:
            drones = {}  # sender_id -> (lat, lng, received_at)

            # Only query message types that indicate an actual drone
            for model_class in [LocationMessage, BasicIdMessage]:
                results = session.query(
                    model_class.sender_id,
                    model_class.received_at
                ).filter(model_class.received_at > time_threshold)\
                 .order_by(model_class.received_at.desc()).all()
                for row in results:
                    sid, ts = row[0], row[1]
                    if sid not in drones or ts > drones[sid][2]:
                        drones[sid] = (None, None, ts)

            # Try to get location data for each sender
            loc_results = session.query(
                LocationMessage.sender_id,
                LocationMessage.latitude,
                LocationMessage.longitude,
            ).filter(LocationMessage.received_at > time_threshold)\
             .order_by(LocationMessage.received_at.desc()).all()
            for row in loc_results:
                sid, lat, lng = row[0], row[1], row[2]
                if sid in drones:
                    drones[sid] = (lat, lng, drones[sid][2])

            result = []
            for sender_id, (lat, lng, _) in drones.items():
                # Only include drones that actually have a known position
                if lat is not None and lng is not None:
                    result.append(MinimalDroneDto(sender_id=sender_id, position=Position(default=True, lat=lat, lng=lng)))
            return result

    def get_drone_state(self, sender_id: str) -> DroneDto:
        with Session(self.db_engine) as session:
            basic_id = session.query(BasicIdMessage).filter(BasicIdMessage.sender_id == sender_id).order_by(BasicIdMessage.received_at.desc()).first()
            location = session.query(LocationMessage).filter(LocationMessage.sender_id == sender_id).order_by(LocationMessage.received_at.desc()).first()
            system = session.query(SystemMessage).filter(SystemMessage.sender_id == sender_id).order_by(SystemMessage.received_at.desc()).first()
            first_location = session.query(LocationMessage).filter(LocationMessage.sender_id == sender_id).order_by(LocationMessage.received_at.asc()).first()
            operator = session.query(OperatorMessage).filter(OperatorMessage.sender_id == sender_id).order_by(OperatorMessage.received_at.desc()).first()
            selfid = session.query(SelfIdMessage).filter(SelfIdMessage.sender_id == sender_id).order_by(SelfIdMessage.received_at.desc()).first()
            
        pilot_position = Position(default=True, lat=system.pilot_latitude, lng=system.pilot_longitude) if system else None
        drone_position = Position(default=True, lat=location.latitude, lng=location.longitude) if location else None

        return DroneDto(
            sender_id=sender_id,
            serial_number=basic_id.uas_id if basic_id and basic_id.uas_id else (sender_id or "Unknown"),
            position=drone_position,
            pilot_position=pilot_position,
            home_position=Position(default=True, lat=first_location.latitude, lng=first_location.longitude) if first_location else None,
            rotation=None,
            altitude=int(location.height_above_takeoff) if location and location.height_above_takeoff is not None else None,
            height=int(location.height_above_takeoff) if location and location.height_above_takeoff is not None else None,
            x_speed=location.speed if location else None,
            y_speed=location.vertical_speed if location else None,
            z_speed=None,
            spoofed=is_spoofed(drone_position, pilot_position) if drone_position and pilot_position else None,
            flight_purpose=selfid.description if selfid else None,
            operator_id=operator.operator_id if operator else None,
            ua_type=basic_id.ua_type if basic_id else None
        )
    
    def get_drone_flight_start_times(self, sender_id: str, activity_offset: timedelta) -> List[datetime]:
        with Session(self.db_engine) as session:
            query = session.query(LocationMessage) \
                .filter(LocationMessage.sender_id == sender_id) \
                .order_by(LocationMessage.received_at.asc())

            flight_start_times = []
            latest_timestamp = None

            for drone in query:
                if latest_timestamp is None or drone.received_at > latest_timestamp + activity_offset:
                    latest_timestamp = drone.received_at
                    flight_start_times.append(latest_timestamp)

            return flight_start_times
    
    def get_flight_history(self, sender_id: str, flight: datetime, activity_offset: timedelta) -> List[FlightPathPointDto]:
        with Session(self.db_engine) as session:
            query = session.query(LocationMessage) \
                .filter(LocationMessage.sender_id == sender_id) \
                .filter(LocationMessage.received_at >= flight) \
                .order_by(LocationMessage.received_at.asc())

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
                    altitude=drone.height_above_takeoff
                ))

            return path

    def exists(self, sender_id: str) -> bool:
        """
        Check if a database entry exists for the given sender_id.
        Checks both BasicIdMessage and LocationMessage — either is sufficient
        to confirm this is a real drone.

        Args:
            sender_id: The sender's identifier (MAC address for WiFi)

        Returns:
            True if an entry exists, False otherwise.
        """
        with Session(self.db_engine) as session:
            has_basic = session.query(BasicIdMessage).filter(BasicIdMessage.sender_id == sender_id).first() is not None
            has_location = session.query(LocationMessage).filter(LocationMessage.sender_id == sender_id).first() is not None
        return has_basic or has_location
