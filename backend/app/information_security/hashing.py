"""
تشفير كلمة المرور من الصفر (بدون hashlib أو hmac أو أي مكتبة جاهزة).
المعايير المستخدمة:
1. SHA-256 (حسب معيار FIPS 180-4).
2. HMAC-SHA256 (حسب معيار RFC 2104 / RFC 4231).
3. PBKDF2-HMAC-SHA256 بـ 10,000 تكرار (حسب معيار NIST SP 800-132).
صيغة التخزين: iterations$salt$hash
"""
import os

# عدد التكرارات الافتراضي في PBKDF2
DEFAULT_ITERATIONS = 10000

# القيم الأولية الثابتة في معيار FIPS 180-4 (الجذر التربيعي لأول 8 أعداد أولية)
H_INIT = [
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
]

# ثوابت الجولات الـ 64 في معيار FIPS 180-4 (الجذر التكعيبي لأول 64 عدد أولي)
K_CONSTANTS = [
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
]


def rotate_right(value: int, bits: int) -> int:
    """تدوير بتات الرقم لليمين داخل 32 بت (ROTR)."""
    return ((value >> bits) | (value << (32 - bits))) & 0xFFFFFFFF


def sha256_bytes(data: bytes) -> bytes:
    """تنفيذ كامل لـ SHA-256 حسب FIPS 180-4 وإرجاع 32 بايت."""
    # 1. تجهيز الرسالة (Padding): إضافة بت 1 (0x80) ثم أصفار ثم الطول بالبت في 8 بايت
    bit_length = len(data) * 8
    padded = bytearray(data)
    padded.append(0x80)
    while len(padded) % 64 != 56:
        padded.append(0x00)
    padded.extend(bit_length.to_bytes(8, "big"))

    h = list(H_INIT)

    # 2. معالجة كل بلوك بحجم 64 بايت (512 بت)
    offset = 0
    while offset < len(padded):
        block = padded[offset : offset + 64]
        offset += 64

        # تقسيم البلوك إلى 16 كلمة (كل كلمة 32 بت)
        w = []
        i = 0
        while i < 64:
            w.append(int.from_bytes(block[i : i + 4], "big"))
            i += 4

        # توسيع الـ 16 كلمة إلى 64 كلمة
        i = 16
        while i < 64:
            s0 = rotate_right(w[i - 15], 7) ^ rotate_right(w[i - 15], 18) ^ (w[i - 15] >> 3)
            s1 = rotate_right(w[i - 2], 17) ^ rotate_right(w[i - 2], 19) ^ (w[i - 2] >> 10)
            w.append((w[i - 16] + s0 + w[i - 7] + s1) & 0xFFFFFFFF)
            i += 1

        a, b, c, d, e, f, g, hh = h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7]

        # 3. تنفيذ 64 جولة ضغط
        i = 0
        while i < 64:
            s1 = rotate_right(e, 6) ^ rotate_right(e, 11) ^ rotate_right(e, 25)
            ch = (e & f) ^ ((~e) & g)
            temp1 = (hh + s1 + ch + K_CONSTANTS[i] + w[i]) & 0xFFFFFFFF

            s0 = rotate_right(a, 2) ^ rotate_right(a, 13) ^ rotate_right(a, 22)
            maj = (a & b) ^ (a & c) ^ (b & c)
            temp2 = (s0 + maj) & 0xFFFFFFFF

            hh = g
            g = f
            f = e
            e = (d + temp1) & 0xFFFFFFFF
            d = c
            c = b
            b = a
            a = (temp1 + temp2) & 0xFFFFFFFF
            i += 1

        for idx, val in enumerate((a, b, c, d, e, f, g, hh)):
            h[idx] = (h[idx] + val) & 0xFFFFFFFF

    out = bytearray()
    for val in h:
        out.extend(val.to_bytes(4, "big"))
    return bytes(out)


def sha256_hex(data: bytes) -> str:
    """إرجاع بصمة SHA-256 كنص Hex (64 حرف)."""
    return sha256_bytes(data).hex()


def hmac_sha256(key: bytes, message: bytes) -> bytes:
    """تنفيذ HMAC-SHA256 من الصفر: H((K' XOR opad) || H((K' XOR ipad) || message))."""
    block_size = 64  # حجم بلوك SHA-256 بالبايت

    # إذا كان المفتاح أطول من 64 بايت نعمل له Hash أولاً
    if len(key) > block_size:
        key = sha256_bytes(key)
    # إذا كان أقصر من 64 بايت نكمله بأصفار
    if len(key) < block_size:
        key = key + b"\x00" * (block_size - len(key))

    # تجهيز ipad (0x36) و opad (0x5c)
    inner_key = bytes(b ^ 0x36 for b in key)
    outer_key = bytes(b ^ 0x5C for b in key)

    inner_hash = sha256_bytes(inner_key + message)
    return sha256_bytes(outer_key + inner_hash)


def pbkdf2_hmac_sha256(password: bytes, salt: bytes, iterations: int, dk_len: int = 32) -> bytes:
    """تنفيذ PBKDF2-HMAC-SHA256 من الصفر بعدد تكرارات محدد."""
    blocks = []
    block_index = 1
    total_len = 0

    while total_len < dk_len:
        # U1 = HMAC(password, salt || INT_32_BE(block_index))
        u = hmac_sha256(password, salt + block_index.to_bytes(4, "big"))
        t = bytearray(u)

        # تكرار من 2 إلى iterations وعمل XOR لكل ناتج مع T
        i = 2
        while i <= iterations:
            u = hmac_sha256(password, u)
            j = 0
            while j < len(t):
                t[j] ^= u[j]
                j += 1
            i += 1

        blocks.append(bytes(t))
        total_len += len(t)
        block_index += 1

    return b"".join(blocks)[:dk_len]


def constant_time_equals(a: str, b: str) -> bool:
    """مقارنة نصين بزمن ثابت يدوياً (بدون ==) لمنع Timing Attacks."""
    if len(a) != len(b):
        return False
    diff = 0
    i = 0
    while i < len(a):
        diff |= ord(a[i]) ^ ord(b[i])
        i += 1
    return diff == 0


def hash_password(password: str, iterations: int = DEFAULT_ITERATIONS) -> str:
    """توليد Salt عشوائي وحساب PBKDF2-HMAC-SHA256 وتخزينه بصيغة iterations$salt$hash."""
    salt_hex = os.urandom(16).hex()
    dk = pbkdf2_hmac_sha256(password.encode("utf-8"), salt_hex.encode("utf-8"), iterations, 32)
    return f"{iterations}${salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """التحقق من الباسورد بمقارنة الهاش المخزن (iterations$salt$hash) بزمن ثابت."""
    if not password or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3:
        return False
    try:
        iterations = int(parts[0])
    except ValueError:
        return False
    salt_hex, expected_hex = parts[1], parts[2]
    dk = pbkdf2_hmac_sha256(password.encode("utf-8"), salt_hex.encode("utf-8"), iterations, 32)
    return constant_time_equals(dk.hex(), expected_hex)
