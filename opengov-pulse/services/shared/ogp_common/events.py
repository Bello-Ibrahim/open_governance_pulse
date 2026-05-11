"""
Kafka event publishing and consuming utilities.
"""

import os
import json
import logging
from datetime import datetime
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass, asdict
import uuid

from confluent_kafka import Producer, Consumer, KafkaError

logger = logging.getLogger(__name__)

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9093")


@dataclass
class Event:
    event_type: str
    entity_type: str
    entity_id: str
    payload: Dict[str, Any]
    event_id: str = None
    timestamp: str = None
    source_service: str = None

    def __post_init__(self):
        if self.event_id is None:
            self.event_id = str(uuid.uuid4())
        if self.timestamp is None:
            self.timestamp = datetime.utcnow().isoformat() + "Z"
        if self.source_service is None:
            self.source_service = os.getenv("SERVICE_NAME", "unknown")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), default=str)


class KafkaProducer:
    def __init__(self, bootstrap_servers: str = None):
        self.bootstrap_servers = bootstrap_servers or KAFKA_BOOTSTRAP_SERVERS
        self.producer = Producer({
            "bootstrap.servers": self.bootstrap_servers,
            "client.id": os.getenv("SERVICE_NAME", "ogp-service"),
            "acks": "all",
            "retries": 3,
            "linger.ms": 5,
            "batch.size": 16384,
        })

    def _delivery_callback(self, err, msg):
        if err:
            logger.error(f"Message delivery failed: {err}")
        else:
            logger.debug(f"Message delivered to {msg.topic()} [{msg.partition()}]")

    def publish(
        self,
        topic: str,
        event: Event,
        key: Optional[str] = None,
    ) -> None:
        key = key or event.entity_id
        try:
            self.producer.produce(
                topic=topic,
                key=key.encode("utf-8") if key else None,
                value=event.to_json().encode("utf-8"),
                callback=self._delivery_callback,
            )
            self.producer.poll(0)
        except Exception as e:
            logger.error(f"Failed to publish event: {e}")
            raise

    def flush(self, timeout: float = 10.0) -> int:
        return self.producer.flush(timeout)

    def close(self) -> None:
        self.flush()


class KafkaConsumer:
    def __init__(
        self,
        topics: list,
        group_id: str,
        bootstrap_servers: str = None,
    ):
        self.bootstrap_servers = bootstrap_servers or KAFKA_BOOTSTRAP_SERVERS
        self.consumer = Consumer({
            "bootstrap.servers": self.bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
        })
        self.consumer.subscribe(topics)
        self._running = False

    def consume(
        self,
        handler: Callable[[Event], None],
        timeout: float = 1.0,
    ) -> None:
        self._running = True
        while self._running:
            msg = self.consumer.poll(timeout)
            if msg is None:
                continue

            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                logger.error(f"Consumer error: {msg.error()}")
                continue

            try:
                data = json.loads(msg.value().decode("utf-8"))
                event = Event(**data)
                handler(event)
            except Exception as e:
                logger.error(f"Failed to process message: {e}")

    def stop(self) -> None:
        self._running = False
        self.consumer.close()


class EventPublisher:
    TOPICS = {
        "budget": "ogp.budget.events",
        "procurement": "ogp.procurement.events",
        "legislative": "ogp.legislative.events",
        "judicial": "ogp.judicial.events",
        "citizen": "ogp.citizen.events",
        "anomaly": "ogp.anomaly.events",
        "audit": "ogp.audit.events",
    }

    def __init__(self):
        self._producer: Optional[KafkaProducer] = None

    @property
    def producer(self) -> KafkaProducer:
        if self._producer is None:
            self._producer = KafkaProducer()
        return self._producer

    def publish_budget_event(
        self,
        event_type: str,
        entity_id: str,
        payload: Dict[str, Any],
    ) -> None:
        event = Event(
            event_type=event_type,
            entity_type="BUDGET",
            entity_id=entity_id,
            payload=payload,
        )
        self.producer.publish(self.TOPICS["budget"], event)

    def publish_procurement_event(
        self,
        event_type: str,
        entity_id: str,
        payload: Dict[str, Any],
    ) -> None:
        event = Event(
            event_type=event_type,
            entity_type="PROCUREMENT",
            entity_id=entity_id,
            payload=payload,
        )
        self.producer.publish(self.TOPICS["procurement"], event)

    def publish_anomaly_detected(
        self,
        entity_type: str,
        entity_id: str,
        anomaly_type: str,
        severity: str,
        details: Dict[str, Any],
    ) -> None:
        event = Event(
            event_type="ANOMALY_DETECTED",
            entity_type=entity_type,
            entity_id=entity_id,
            payload={
                "anomaly_type": anomaly_type,
                "severity": severity,
                "details": details,
            },
        )
        self.producer.publish(self.TOPICS["anomaly"], event)

    def publish_grievance_event(
        self,
        event_type: str,
        tracking_number: str,
        payload: Dict[str, Any],
    ) -> None:
        event = Event(
            event_type=event_type,
            entity_type="GRIEVANCE",
            entity_id=tracking_number,
            payload=payload,
        )
        self.producer.publish(self.TOPICS["citizen"], event)

    def close(self) -> None:
        if self._producer:
            self._producer.close()
