"""Offline Hermes invites. No network service is needed to draw the QR."""
import ipaddress
import io
import subprocess
from PIL import Image
from protocol import PORT, valid_token

NETWORKS = tuple(ipaddress.ip_network(cidr) for cidr in
                 ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

def private_host(address):
    try:
        ip = ipaddress.IPv4Address(address)
        return any(ip in network for network in NETWORKS)
    except ValueError:
        return False

def invite_url(address, token=''):
    if not private_host(address):
        raise ValueError('Select the laptop Wi-Fi address first.')
    if token:
        if not valid_token(token):
            raise ValueError('Invalid room code.')
        return f'http://{address}:{PORT}/?t={token}'
    return f'http://{address}:{PORT}/'

def qr_image(address, token=''):
    text = invite_url(address, token)
    try:
        import qrcode
    except ImportError:
        result = subprocess.run(['qrencode','-o','-','-l','M','-s','7','-m','4',text],
                                stdout=subprocess.PIPE,check=True,timeout=4)
        return Image.open(io.BytesIO(result.stdout)).convert('RGBA').convert('RGB')
    code = qrcode.QRCode(box_size=7, border=4)
    code.add_data(text)
    code.make(fit=True)
    return code.make_image().convert('RGB')
