"""Sign in to your free F1 account so FastF1 can download timing and telemetry.

    python -m pitwall.login

F1's timing server needs a signed-in account. FastF1 stores the sign-in on this
PC and reuses it until it expires (about 4 days), then you run this again.
To renew it automatically, set the F1_USERNAME and F1_PASSWORD environment variables.
"""
from __future__ import annotations

import sys


def main() -> int:
    try:
        from fastf1.internals.f1account import get_token
    except ImportError:
        print("This FastF1 version has no F1 account sign-in. Upgrade with: pip install -U fastf1")
        return 1
    from pitwall.data import f1_signin_expiry

    force = "--force" in sys.argv
    print("Signing in to your F1 account (create one free at formula1.com if you need to)...")
    try:
        get_token(force_renew=force)
    except Exception as exc:
        print(f"Sign-in failed: {exc}")
        return 1
    exp = f1_signin_expiry()
    print(f"Signed in. Valid until {exp:%a %d %b %H:%M}." if exp is not None else "Signed in.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
