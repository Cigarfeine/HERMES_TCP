"""Offline Hermes invites. No network service is needed to draw the QR."""
import ipaddress
import io
import subprocess
from PIL import Image
from protocol import PORT

NETWORKS = tuple(ipaddress.ip_network(cidr) for cidr in
                 ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

def private_host(address):
    try:
        ip = ipaddress.IPv4Address(address)
        return any(ip in network for network in NETWORKS)
    except ValueError:
        return False

def qr_image(address):
    if not private_host(address):
        raise ValueError('Select the laptop Wi-Fi address first.')
    text = f'hermes://join/{address}:{PORT}'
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
