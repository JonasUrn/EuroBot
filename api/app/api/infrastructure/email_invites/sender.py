import smtplib
from email.message import EmailMessage
from typing import Annotated

from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.infrastructure.database import get_database
from app.config import config


class EmailSender:
    async def send(self, *, to_email: str, subject: str, body: str) -> None:
        raise NotImplementedError


class SmtpEmailSender(EmailSender):
    async def send(self, *, to_email: str, subject: str, body: str) -> None:
        message = EmailMessage()
        from_name = config.get("smtp_from_name")
        from_email = config["smtp_from_email"]
        message["From"] = f"{from_name} <{from_email}>" if from_name else from_email
        message["To"] = to_email
        message["Subject"] = subject
        message.set_content(body)

        with smtplib.SMTP(config["smtp_host"], config["smtp_port"]) as smtp:
            if config["smtp_use_tls"]:
                smtp.starttls()
            if config.get("smtp_username"):
                smtp.login(config["smtp_username"], config["smtp_password"])
            smtp.send_message(message)


class OutboxEmailSender(EmailSender):
    def __init__(self, db: AsyncIOMotorDatabase):
        self._collection = db["email_outbox"]

    async def send(self, *, to_email: str, subject: str, body: str) -> None:
        await self._collection.insert_one(
            {
                "to_email": to_email,
                "subject": subject,
                "body": body,
            }
        )


def get_email_sender(
    db: Annotated[AsyncIOMotorDatabase, Depends(get_database)],
) -> EmailSender:
    if config.get("email_delivery_mode", "smtp").lower() == "outbox":
        return OutboxEmailSender(db)
    return SmtpEmailSender()
