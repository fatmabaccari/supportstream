import argparse
import logging
import os
import random
import time
import uuid
from datetime import UTC, datetime

from confluent_kafka import Producer
from pydantic import BaseModel, ConfigDict, Field

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("supportstream.simulator")


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket_id: str
    customer_id: str
    created_at: datetime
    message: str = Field(min_length=5)
    channel: str
    language: str
    product: str
    status: str


MESSAGES = {
    "normal": [
        # Account
        "I need help with my account",
        "How can I update my profile?",
        "I cannot log in to my account",
        "I forgot my password",
        "I did not receive the password reset email",
        # Subscription and billing
        "I have a question about my subscription",
        "I would like to change my plan",
        "My invoice this month is incorrect",
        # Payments
        "How can I request a refund?",
        "Where can I check the status of my refund request?",
        # Technical
        "The application is very slow",
        "The application crashes every time I open it",
        "An error appears when I confirm my order",
        # Delivery
        "My order has still not arrived",
        # Positive feedback
        "Thank you, the support team was perfect",
        "Great service, thanks for your quick help",
        # Negative feedback
        "I am very disappointed, the service is bad",
        # Other
        "Hello, how can I contact a support agent?",
    ],
    "crisis": [
        "My payment was charged twice",
        "The entire application is unavailable",
        "I lost access to my account",
        "Your service has been down for hours",
        "I demand an immediate refund",
        "This is the third time my transaction failed",
        "Urgent: my account is blocked",
        "Unauthorized charge on my account, this is urgent",
    ],
}

CHANNELS = ["email", "chat", "phone", "web"]

PRODUCTS = [
    "payment",
    "account",
    "mobile_app",
    "subscription",
    "delivery",
]


def generate_ticket(crisis: bool = False) -> Ticket:
    scenario = "crisis" if crisis else "normal"

    return Ticket(
        ticket_id=str(uuid.uuid4()),
        customer_id=f"CUS-{random.randint(1000, 9999)}",
        created_at=datetime.now(UTC),
        message=random.choice(MESSAGES[scenario]),
        channel=random.choice(CHANNELS),
        language="en",
        product=random.choice(PRODUCTS),
        status="open",
    )


def delivery_report(error, message):
    if error:
        logger.error("Delivery failed: %s", error)
    else:
        logger.info(
            "Ticket delivered | topic=%s | partition=%s",
            message.topic(),
            message.partition(),
        )


def create_producer():
    return Producer({
        "bootstrap.servers": os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS",
            "kafka:19092",
        ),
        "client.id": "supportstream-simulator",
        "acks": "all",
        "enable.idempotence": True,
        "retries": 10,
    })


def publish_ticket(
    producer: Producer,
    ticket: Ticket,
    topic: str,
):
    payload = ticket.model_dump_json()

    producer.produce(
        topic=topic,
        key=ticket.customer_id.encode("utf-8"),
        value=payload.encode("utf-8"),
        callback=delivery_report,
    )

    producer.poll(0)


def run(count: int, interval: float, crisis: bool, crisis_rate: float):
    topic = os.getenv("KAFKA_TOPIC", "tickets.raw")

    producer = create_producer()

    logger.info("Starting SupportStream simulator (EN)")
    logger.info("Topic: %s", topic)
    logger.info(
        "Crisis scenario: %s | crisis rate: %.0f%%",
        crisis,
        crisis_rate * 100,
    )

    generated = 0

    try:
        while count == 0 or generated < count:
            is_crisis = crisis or random.random() < crisis_rate

            ticket = generate_ticket(crisis=is_crisis)

            publish_ticket(
                producer=producer,
                ticket=ticket,
                topic=topic,
            )

            generated += 1

            logger.info(
                "Ticket generated %s | %s",
                ticket.ticket_id,
                ticket.message,
            )

            time.sleep(interval)

    except KeyboardInterrupt:
        logger.info("Simulator interrupted")

    finally:
        producer.flush()

        logger.info("Simulator stopped. Total generated: %s", generated)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help="Number of tickets. 0 = infinite generation.",
    )

    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Seconds between two tickets.",
    )

    parser.add_argument(
        "--crisis",
        action="store_true",
        help="All tickets are crisis tickets.",
    )

    parser.add_argument(
        "--crisis-rate",
        type=float,
        default=0.0,
        help="Share of crisis tickets (0 to 1), for example 0.2 for 20%%.",
    )

    args = parser.parse_args()

    run(
        count=args.count,
        interval=args.interval,
        crisis=args.crisis,
        crisis_rate=args.crisis_rate,
    )