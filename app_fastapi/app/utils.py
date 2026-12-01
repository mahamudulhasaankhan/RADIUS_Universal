from Crypto.Hash import MD4


def generate_nt_hash(password: str) -> str:
    md4 = MD4.new()
    md4.update(password.encode("utf-16le"))
    return md4.hexdigest().upper()