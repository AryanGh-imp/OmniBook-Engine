"""Create a local RS256 key pair without overwriting existing files."""

import argparse
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def generate(directory: Path) -> tuple[Path, Path]:
    private_path = directory / "private.pem"
    public_path = directory / "public.pem"
    for path in (private_path, public_path):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")
    directory.mkdir(parents=True, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    private_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    public_path.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    if os.name != "nt":
        private_path.chmod(0o600)
        public_path.chmod(0o644)
    return private_path, public_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New private directory for the key pair")
    args = parser.parse_args()
    try:
        private, public = generate(args.directory.resolve())
    except (FileExistsError, OSError) as error:
        raise SystemExit(f"Error: {error}") from None
    print(f"Created {private} and {public}. Keep the private key private.")
