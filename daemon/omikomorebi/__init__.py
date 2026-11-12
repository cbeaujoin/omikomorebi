"""The Omikomorebi bridge daemon.

Owns the conversation (agent → strict character JSON), speaks NDJSON over one unix
socket to the QML overlay and the bar widget, and mirrors its state to a file
the bar can read when the socket is down.
"""

__version__ = "0.18.10"
