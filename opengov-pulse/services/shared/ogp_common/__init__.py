"""
OpenGov Pulse Common Library
Shared utilities for all microservices
"""

from .database import get_db, get_db_session, DatabaseManager
from .auth import JWTHandler, APIKeyAuth, get_current_user, require_role
from .events import KafkaProducer, KafkaConsumer, EventPublisher
from .cache import RedisCache, cached
from .schemas import (
    PaginationParams,
    PaginatedResponse,
    BaseEntitySchema,
    AuditInfo,
    ErrorResponse,
)

__version__ = "1.0.0"

__all__ = [
    "get_db",
    "get_db_session",
    "DatabaseManager",
    "JWTHandler",
    "APIKeyAuth",
    "get_current_user",
    "require_role",
    "KafkaProducer",
    "KafkaConsumer",
    "EventPublisher",
    "RedisCache",
    "cached",
    "PaginationParams",
    "PaginatedResponse",
    "BaseEntitySchema",
    "AuditInfo",
    "ErrorResponse",
]
