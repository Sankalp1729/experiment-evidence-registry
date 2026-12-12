"""Detached Ed25519 signatures over canonical registry receipts."""

import base64
import hashlib
import json


def canonical(receipt):
    return json.dumps(receipt, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def generate(private_path, public_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    with private_path.open("xb") as stream:
        stream.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))
    with public_path.open("xb") as stream:
        stream.write(key.public_key().public_bytes(serialization.Encoding.PEM,
                                                  serialization.PublicFormat.SubjectPublicKeyInfo))


def sign(receipt, path):
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    key = load_pem_private_key(path.read_bytes(), password=None)
    fingerprint = hashlib.sha256(key.public_key().public_bytes_raw()).hexdigest()
    return {"algorithm": "ed25519", "key_sha256": fingerprint,
            "value": base64.b64encode(key.sign(canonical(receipt))).decode("ascii")}


def check(receipt, path):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.serialization import load_pem_public_key

    signature = receipt.get("signature", {})
    key = load_pem_public_key(path.read_bytes())
    try:
        if (signature.get("algorithm") != "ed25519"
                or signature.get("key_sha256") != hashlib.sha256(key.public_bytes_raw()).hexdigest()):
            return False
        key.verify(base64.b64decode(signature["value"], validate=True),
                   canonical({name: value for name, value in receipt.items() if name != "signature"}))
    except (InvalidSignature, KeyError, ValueError, TypeError, AttributeError):
        return False
    return True
