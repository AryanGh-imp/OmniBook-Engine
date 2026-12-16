"""Create a new private directory for disposable loopback Compose development."""

import argparse
import ipaddress
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from sqlalchemy.engine import URL


def private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=3072)


def pem(key: rsa.RSAPrivateKey) -> bytes:
    return key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )


def certificate(
    key: rsa.RSAPrivateKey,
    issuer_key: rsa.RSAPrivateKey,
    subject: str,
    issuer: x509.Name,
    names: list[x509.GeneralName],
    *,
    ca: bool = False,
) -> x509.Certificate:
    now = datetime.now(timezone.utc)
    builder = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, subject)]))
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=14))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=0 if ca else None), critical=True)
    )
    if names:
        builder = builder.add_extension(x509.SubjectAlternativeName(names), critical=False)
    return builder.sign(issuer_key, hashes.SHA256())


def generate(directory: Path) -> None:
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    ca_key, db_key, proxy_key, jwt_key = [private_key() for _ in range(4)]
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Disposable development CA")])
    ca = certificate(ca_key, ca_key, "Disposable development CA", issuer, [], ca=True)
    db = certificate(db_key, ca_key, "db", issuer, [x509.DNSName("db")])
    proxy = certificate(
        proxy_key,
        ca_key,
        "localhost",
        issuer,
        [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))],
    )
    values = {
        "db_password": secrets.token_urlsafe(36).encode(),
        "runtime_password": secrets.token_urlsafe(36).encode(),
        "migration_password": secrets.token_urlsafe(36).encode(),
        "db_key": pem(db_key),
        "proxy_key": pem(proxy_key),
        "jwt_private": pem(jwt_key),
        "jwt_public": jwt_key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ),
        "ca_cert": ca.public_bytes(serialization.Encoding.PEM),
        "db_cert": db.public_bytes(serialization.Encoding.PEM),
        "proxy_cert": proxy.public_bytes(serialization.Encoding.PEM),
    }
    for name, role, password in [
        ("runtime_url", "omnibook_runtime_login", "runtime_password"),
        ("migration_url", "omnibook_migration_login", "migration_password"),
    ]:
        url = URL.create(
            "postgresql+psycopg",
            username=role,
            password=values[password].decode(),
            host="db",
            database="omnibook",
            query={"sslmode": "verify-full", "sslrootcert": "/run/secrets/ca_cert"},
        )
        values[name] = url.render_as_string(hide_password=False).encode()
    for name, value in values.items():
        path = directory / name
        path.write_bytes(value)
        # The private parent directory protects host access. Individual Docker secret
        # mounts must be readable by each container's unprivileged account.
        path.chmod(0o444)
    env_path = directory / ".env"
    env_path.write_text(
        "# Generated disposable development configuration. Keep this directory private.\n"
        f'OMNIBOOK_SECRET_FILES="{directory.as_posix()}"\n'
        "OMNIBOOK_JWT_ISSUER=https://localhost\n"
        "OMNIBOOK_JWT_AUDIENCE=omnibook-engine\n"
        'OMNIBOOK_ALLOWED_HOSTS=["localhost"]\n'
        "OMNIBOOK_CORS_ORIGINS=[]\n"
        "OMNIBOOK_ENABLE_DOCS=1\n"
        "OMNIBOOK_BIND_ADDRESS=127.0.0.1\n"
        "OMNIBOOK_HTTPS_PORT=8443\n",
        encoding="utf8",
        newline="\n",
    )
    if os.name != "nt":
        env_path.chmod(0o600)
    print("Created disposable secrets, .env and 14-day certificates. Keep this directory private.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directory", type=Path, help="New directory under an existing private parent"
    )
    args = parser.parse_args()
    generate(args.directory.resolve())
