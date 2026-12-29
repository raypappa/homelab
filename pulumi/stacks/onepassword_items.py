"""Shared builders for common 1Password item argument patterns."""

import pulumi


def generated_login_item_args(
    *,
    title: str,
    username: str,
    vault: pulumi.Input[str],
    password_length: int,
    symbols: bool,
) -> dict:
    """Build Login item arguments using 1Password's password generator."""
    return {
        "category": "login",
        "title": title,
        "vault": vault,
        "username": username,
        "password_recipe": {
            "length": password_length,
            "letters": True,
            "digits": True,
            "symbols": symbols,
        },
    }
