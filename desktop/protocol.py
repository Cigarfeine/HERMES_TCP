import struct
import network_utils as net

APP_NAME = 'Hermes'
PORT = 8890
LIMIT = 10 * 1024 * 1024

def receive(sock):
    # Bound the declared size before requesting the payload.
    header = net.recvall(sock, net.HEADER_SIZE)
    if not header:
        raise EOFError
    size, = struct.unpack(net.HEADER_FORMAT, header)
    if not 1 <= size <= LIMIT + 512:
        raise ValueError("Invalid frame size")
    data = net.recvall(sock, size)
    if not data:
        raise EOFError
    return data[:1], data[1:]

def filename_ok(name):
    return (0 < len(name.encode()) <= 240 and name not in ('.','..')
            and name.isprintable() and not any(c in name for c in '/\\:'))
