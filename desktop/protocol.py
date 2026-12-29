import re
import secrets
import struct
import network_utils as net

APP_NAME = 'Hermes'
PORT = 8890
LIMIT = 10 * 1024 * 1024
TOKEN_RE = re.compile(r'^[A-Za-z0-9_-]{1,32}$')

def valid_token(token: str) -> bool:
    return bool(TOKEN_RE.fullmatch(token))

def generate_token() -> str:
    return secrets.token_hex(3).upper()

def receive(sock):
    # Bound the declared size before requesting the payload.
    # Let TimeoutError propagate only when idle before the header starts.
    header = net.recvall(sock, net.HEADER_SIZE)
    if not header:
        raise EOFError
    size, = struct.unpack(net.HEADER_FORMAT, header)
    if not 1 <= size <= LIMIT + 512:
        raise ValueError("Invalid frame size")
    try:
        data = net.recvall(sock, size)
    except TimeoutError as exc:
        raise EOFError from exc
    if not data:
        raise EOFError
    return data[:1], data[1:]

def filename_ok(name):
    return (0 < len(name.encode()) <= 240 and name not in ('.','..')
            and name.isprintable() and not any(c in name for c in '/\\:'))
