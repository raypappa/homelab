"""Stable 1Password vault identifiers used by Pulumi-managed items."""

HOMELAB_VAULT_ID = "ncwe4f2fq55zulbsdlldlc7kmi"

VAULT_IDS = {
    "Homelab": HOMELAB_VAULT_ID,
}


def vault_id(name: str = "Homelab") -> str:
    """Return a known vault ID without making a 1Password API lookup."""
    try:
        return VAULT_IDS[name]
    except KeyError as exc:
        raise ValueError(
            f"No static 1Password vault ID configured for {name!r}"
        ) from exc
