#!/usr/bin/env python3
"""Hardened Windows `fcntl.flock` shim using byte-0 `msvcrt.locking`.

Fixes two defects common in naive `msvcrt.locking` wrappers:
1. Always seeks to byte offset 0 before locking and unlocking so file-pointer
   movements never leak locks or unlock the wrong byte range.
2. Retries transient lock contention with bounded backoff instead of silently
   falling through unlocked on the first collision.
"""

from __future__ import annotations

import msvcrt
import os
import time

LOCK_SH = 1
LOCK_EX = 2
LOCK_NB = 4
LOCK_UN = 8

_LOCK_BYTES = 1


def flock(fd: int, operation: int) -> None:
    if operation & LOCK_UN:
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, _LOCK_BYTES)
        except OSError:
            pass
        return

    if operation & LOCK_NB:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, _LOCK_BYTES)
        return

    deadline = time.monotonic() + 15.0
    delay = 0.01
    last_err: OSError | None = None
    while True:
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, _LOCK_BYTES)
            return
        except OSError as exc:
            last_err = exc
            if time.monotonic() >= deadline:
                break
            time.sleep(delay)
            delay = min(0.15, delay * 1.5)
    if last_err is not None:
        raise last_err
