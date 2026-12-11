"""Generate push keys:  python gen_vapid.py >> .env"""
import base64
from py_vapid import Vapid
from cryptography.hazmat.primitives import serialization as s
v = Vapid(); v.generate_keys()
pub = base64.urlsafe_b64encode(v.public_key.public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint)).rstrip(b"=").decode()
priv = base64.urlsafe_b64encode(v.private_key.private_numbers().private_value.to_bytes(32, "big")).rstrip(b"=").decode()
print(f"VAPID_PUBLIC_KEY={pub}\nVAPID_PRIVATE_KEY={priv}\nVAPID_SUBJECT=mailto:you@example.com")
