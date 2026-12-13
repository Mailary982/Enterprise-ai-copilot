from pwdlib import PasswordHash


password_hash = PasswordHash.recommended()


def hash_password(
    password: str,
) -> str:
    """
    Hash a plaintext password using Argon2.
    """

    return password_hash.hash(
        password
    )


def verify_password(
    password: str,
    password_hash_value: str,
) -> bool:
    """
    Verify a plaintext password against
    its stored Argon2 hash.
    """

    return password_hash.verify(
        password,
        password_hash_value,
    )