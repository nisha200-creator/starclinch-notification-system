
import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

def to_base64url(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")

private_key = ec.generate_private_key(ec.SECP256R1())
private_numbers = private_key.private_numbers()

private_bytes = private_numbers.private_value.to_bytes(32, "big")
public_bytes = private_key.public_key().public_bytes(
    serialization.Encoding.X962,
    serialization.PublicFormat.UncompressedPoint,
)

print("VAPID_PUBLIC_KEY =", to_base64url(public_bytes))
print("VAPID_PRIVATE_KEY =", to_base64url(private_bytes))
