from app.auth.password import (
    hash_password,
    verify_password,
)


def test_password_hash_is_not_plaintext() -> None:

    password = "StrongPassword123!"

    hashed = hash_password(
        password
    )

    assert hashed != password


def test_password_hash_can_be_verified() -> None:

    password = "StrongPassword123!"

    hashed = hash_password(
        password
    )

    assert verify_password(
        password,
        hashed,
    )


def test_wrong_password_is_rejected() -> None:

    password = "StrongPassword123!"

    hashed = hash_password(
        password
    )

    assert not verify_password(
        "WrongPassword123!",
        hashed,
    )


def test_same_password_generates_different_hashes() -> None:

    password = "StrongPassword123!"

    hash_one = hash_password(
        password
    )

    hash_two = hash_password(
        password
    )

    assert hash_one != hash_two

    assert verify_password(
        password,
        hash_one,
    )

    assert verify_password(
        password,
        hash_two,
    )