import base64

from django.core.management.base import BaseCommand


def b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode()


class Command(BaseCommand):
    help = "Web Push uchun yangi VAPID kalit juftligi — chiqqan ikki qatorni .env ga yozing (bir marta; almashtirilsa hamma qayta yoqadi)."

    def handle(self, *args, **opts):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        key = ec.generate_private_key(ec.SECP256R1())
        private = key.private_numbers().private_value.to_bytes(32, 'big')
        public = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        self.stdout.write(f'VAPID_PUBLIC_KEY={b64(public)}\nVAPID_PRIVATE_KEY={b64(private)}')
