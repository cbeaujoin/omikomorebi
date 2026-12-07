"""First-load wiring and provisioning: the code behind `omikomorebi-wire`.

This is the installer/repair path, not the first-run wizard. The shell calls it
on every load, so it must stay idempotent: link the CLI and the user unit,
respect the service-off marker, and provision the optional voice/wakeword
engines when asked.
"""
