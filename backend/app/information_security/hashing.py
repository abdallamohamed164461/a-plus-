import os

# عدد التكرارات الافتراضي في PBKDF2
DEFAULT_ITERATIONS = 10000

# first 8 prime , then take num by num , sqrt of num , then we take Decimal Digits then 
# make mult this by 2 power 32 , take hexa_decimal of this num
H_INIT = [
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
]

# first 64 prime , then take num by num , cubic root of num , then we take Decimal Digits then 
# make mult this by 2 power 32 , take hexa_decimal of this num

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


def rotate_right(value, bits):
    right = value >> bits
    left = value << (32 - bits)

    result = right | left

    return result & 0xFFFFFFFF



def sha256_bytes(data: bytes) -> bytes:

    
    bit_length = len(data) * 8
    padded = bytearray(data)
    padded.append(0x80)
    while len(padded) % 64 != 56:
        padded.append(0x00)
    padded.extend(bit_length.to_bytes(8, "big"))

    h = list(H_INIT)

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
            x = w[i - 15]

            a = rotate_right(x, 7)
            b = rotate_right(x, 18)
            c = x >> 3

            s0 = a ^ b ^ c

            y = w[i - 2]

            a = rotate_right(y, 17)
            b = rotate_right(y, 19)
            c = y >> 10

            s1 = a ^ b ^ c

            
            new_word = w[i - 16] + s0 + w[i - 7] + s1

            new_word = new_word & 0xFFFFFFFF

            w.append(new_word)

            i += 1


        a, b, c, d, e, f, g, hh = h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7]

    

        i = 0
        # هنا كل الفكره اننا هنلوب علشان نغير ال ٨ 
        while i < 64:

            
            x = rotate_right(e, 6)
            y = rotate_right(e, 11)
            z = rotate_right(e, 25)

            s1 = x ^ y ^ z

            
            p1 = e & f
            p2 = (~e) & g

            ch = p1 ^ p2

            
            temp1 = hh + s1 + ch + K_CONSTANTS[i] + w[i]
            temp1 = temp1 & 0xFFFFFFFF

            
            x = rotate_right(a, 2)
            y = rotate_right(a, 13)
            z = rotate_right(a, 22)

            s0 = x ^ y ^ z

            
            p1 = a & b
            p2 = a & c
            p3 = b & c

            maj = p1 ^ p2 ^ p3

            
            temp2 = s0 + maj
            temp2 = temp2 & 0xFFFFFFFF

            
            new_a = temp1 + temp2
            new_a = new_a & 0xFFFFFFFF

            new_e = d + temp1
            new_e = new_e & 0xFFFFFFFF

            hh = g
            g = f
            f = e
            e = new_e

            d = c
            c = b
            b = a
            a = new_a

            i += 1

        # enumerate=> values + indexs هنا دي بترجع ال 
        for idx, val in enumerate((a, b, c, d, e, f, g, hh)):
            h[idx] = (h[idx] + val) & 0xFFFFFFFF

    out = bytearray()
    for val in h:
        out.extend(val.to_bytes(4, "big"))
    return bytes(out)


def sha256_hex(data):
    hash_bytes = sha256_bytes(data)
    hash_hex = hash_bytes.hex()
    return hash_hex



def hmac_sha256(key, message):

    # Step 1: Define SHA-256 block size
    block_size = 64

    # Step 2: If key is longer than 64 bytes, hash it
    if len(key) > block_size:
        key = sha256_bytes(key)

    # Step 3: Add zeros until key becomes 64 bytes
    if len(key) < block_size:
        zeros_needed = block_size - len(key)
        key = key + (b"\x00" * zeros_needed)

    # Step 4: Prepare inner key using XOR with 0x36
    inner_key = bytearray()

    for byte in key:
        new_byte = byte ^ 0x36
        inner_key.append(new_byte)

    # Step 5: Prepare outer key using XOR with 0x5C
    outer_key = bytearray()

    for byte in key:
        new_byte = byte ^ 0x5C
        outer_key.append(new_byte)

    # Step 6: Calculate inner hash
    inner_data = bytes(inner_key) + message
    inner_hash = sha256_bytes(inner_data)

    # Step 7: Calculate final hash
    outer_data = bytes(outer_key) + inner_hash
    final_hash = sha256_bytes(outer_data)

    return final_hash



def pbkdf2_hmac_sha256(password, salt, iterations, dk_len=32):

    # Step 1: Prepare variables
    blocks = []
    block_index = 1
    total_len = 0

    # Step 2: Generate blocks until we get enough bytes
    while total_len < dk_len:

        # Step 3: Convert block index to 4 bytes (Big Endian)
        index_bytes = block_index.to_bytes(4, "big")

        # Step 4: Calculate the first HMAC
        data = salt + index_bytes
        u = hmac_sha256(password, data)

        # Step 5: Initialize T with the first U
        t = bytearray(u)

        # Step 6: Repeat HMAC according to iterations
        i = 2

        while i <= iterations:

            u = hmac_sha256(password, u)

            # XOR the new U with T
            j = 0

            while j < len(t):
                t[j] = t[j] ^ u[j]
                j += 1

            i += 1

        # Step 7: Save the generated block
        blocks.append(bytes(t))

        total_len = total_len + len(t)

        # Move to the next block
        block_index += 1

    # Step 8: Combine all blocks
    result = b""

    for block in blocks:
        result = result + block

    # Return exactly the requested length
    return result[:dk_len]



def constant_time_equals(a, b):

    # Step 1: Check if both strings have the same length
    if len(a) != len(b):
        return False

    # Step 2: Create a variable to store differences
    diff = 0

    # Step 3: Compare every character
    for i in range(len(a)):

        char1 = ord(a[i])
        char2 = ord(b[i])

        result = char1 ^ char2

        diff = diff | result

    # Step 4: If diff is zero, strings are equal
    if diff == 0:
        return True
    else:
        return False



def hash_password(password: str, iterations: int = DEFAULT_ITERATIONS) -> str:
    """توليد Salt عشوائي وحساب PBKDF2-HMAC-SHA256 وتخزينه بصيغة iterations$salt$hash."""
    salt_hex = os.urandom(16).hex()
    dk = pbkdf2_hmac_sha256(
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        iterations,
        32)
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
