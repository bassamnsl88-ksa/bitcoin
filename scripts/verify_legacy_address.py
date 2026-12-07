"""تحقّق: هل 1GNpQzGfur4JffesunwihnCDkLHoDy6Xus مشتق من نفس مفتاح مسار الحرق؟

المسار m/84'/0'/1237'/0/0 يعطي hash160 = a8aa3368932c4e64618883c4cf16a5e3309025f6.
من نفس hash160:
  - BIP84 ( SegWit v0 ) → bc1q...
  - P2PKH ( نسخة 0x00 ) → 1...
إذا طابق الثاني العنوان المقتبس، فهو عنوانه نفسه بترميز مختلف.
"""
import hashlib
import sys

H160 = bytes.fromhex("a8aa3368932c4e64618883c4cf16a5e3309025f6")
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58check(payload: bytes) -> str:
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    n = int.from_bytes(payload + chk, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = BASE58[r] + out
    pad = len(payload + chk) - len((payload + chk).lstrip(b"\x00"))
    return "1" * pad + out


p2pkh = b58check(b"\x00" + H160)
p2sh = b58check(b"\x05" + H160)
print("hash160 من المسار      :", H160.hex())
print("P2PKH (1...)           :", p2pkh)
print("P2SH  (3...)           :", p2sh)
print("BIP84 المعروف (bc1q..) : bc1q4z4rx6yn938xgcvgs0zv7949uvcfqf0kpxqtre")
target = "1GNpQzGfur4JffesunwihnCDkLHoDy6Xus"
print()
print("العنوان المقتبس        :", target)
print("يطابق P2PKH لنفس المفتاح:", p2pkh == target)
print("يطابق P2SH لنفس المفتاح :", p2sh == target)
sys.exit(0 if p2pkh == target else 1)
