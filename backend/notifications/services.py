from django.conf import settings
from twilio.rest import Client


def send_whatsapp_message(recipient, message):
    """
    Send a WhatsApp message using the Twilio Sandbox.
    """

    if not settings.TWILIO_ACCOUNT_SID:
        raise ValueError("Twilio Account SID is missing.")

    if not settings.TWILIO_AUTH_TOKEN:
        raise ValueError("Twilio Auth Token is missing.")

    if not settings.TWILIO_WHATSAPP_FROM:
        raise ValueError("Twilio WhatsApp sender number is missing.")

    recipient = recipient.strip()

    # Add country code if the number does not include one.
    # For India, enter a number like +919876543210.
    if not recipient.startswith("+"):
        raise ValueError(
            "Please enter the phone number with country code, "
            "for example +919876543210."
        )

    recipient = f"whatsapp:{recipient}"

    client = Client(
        settings.TWILIO_ACCOUNT_SID,
        settings.TWILIO_AUTH_TOKEN,
    )

    sent_message = client.messages.create(
        body=message,
        from_=settings.TWILIO_WHATSAPP_FROM,
        to=recipient,
    )

    return sent_message.sid