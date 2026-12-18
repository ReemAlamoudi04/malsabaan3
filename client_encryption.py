"""Wire format for browser-encrypted requests. Never load a recipient private key."""
import base64
import hashlib

from cryptography.hazmat.primitives.serialization import load_der_public_key
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey


def binary(value, minimum, maximum):
    if not isinstance(value, str) or len(value) > 4 * ((maximum + 2) // 3):
        raise ValueError('Invalid encrypted field')
    raw = base64.b64decode(value, validate=True)
    if not minimum <= len(raw) <= maximum or base64.b64encode(raw).decode() != value:
        raise ValueError('Invalid encrypted field')
    return raw


def recipient(spki):
    raw = binary(spki, 400, 450)
    key = load_der_public_key(raw)
    if not isinstance(key, RSAPublicKey) or key.key_size != 3072 or key.public_numbers().e != 65537:
        raise ValueError('Expected RSA-3072 public key')
    return base64.b64encode(hashlib.sha256(raw).digest()).decode()


def validate_box(box, kid):
    if not kid or not isinstance(box, dict) or set(box) != {'v','kid','iv','wrapped','data'}:
        raise ValueError('Encrypted data required')
    if type(box['v']) is not int or box['v'] != 1 or box['kid'] != kid:
        raise ValueError('Invalid recipient')
    binary(box['iv'], 12, 12)
    binary(box['wrapped'], 384, 384)
    binary(box['data'], 18, 32768)
