"""Aturan listing yang dipakai bersama oleh API (dan bisa dipakai modul lain, misalnya moderasi laporan)."""

from listings.models import Listing

MODERATION_ACTIONS = ("hide", "unhide")


class ListingConflict(Exception):
    """Aksi tidak cocok dengan status listing saat ini (dibalas 409 oleh API)."""


def is_moderator(user):
    # Sama dengan halaman web /moderation/: hanya superuser. is_staff saja tidak cukup.
    return bool(user and user.is_authenticated and user.is_superuser)


def moderate_listing(listing, action):
    """Sembunyikan (`hide`) atau munculkan kembali (`unhide`) listing.

    `hide` idempoten. `unhide` hanya untuk listing Hidden dan selalu mengembalikan ke Available.
    """
    if action not in MODERATION_ACTIONS:
        raise ValueError(action)
    if action == "hide":
        if listing.status != Listing.Status.HIDDEN:
            listing.status = Listing.Status.HIDDEN
            listing.save(update_fields=["status", "updated_at"])
        return listing
    if listing.status != Listing.Status.HIDDEN:
        raise ListingConflict("Hanya listing yang disembunyikan yang bisa dimunculkan kembali.")
    listing.status = Listing.Status.AVAILABLE
    listing.save(update_fields=["status", "updated_at"])
    return listing
