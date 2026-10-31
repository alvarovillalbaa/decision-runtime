"""Killable trusted local plugins; no credentials, network or filesystem I/O.

This is process containment for curated Python plugins, not an OS sandbox for
hostile native code. The parent authorizes tools and owns all durable writes.
"""

import builtins
import contextlib
import io
import multiprocessing
import os
import resource
import socket
import time

from .trace import encode

MAX_BYTES = 65536


def _denied(*args, **kwargs):
    raise PermissionError("worker_io_denied")


def _entry(connection, function, args):
    try:
        os.environ.clear()
        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        socket.socket = _denied
        socket.create_connection = _denied
        builtins.open = _denied
        io.open = _denied
        os.open = _denied
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = function(*args)
        data = encode({"ok": True, "value": result})
        if len(data) > MAX_BYTES:
            data = encode({"ok": False, "reason": "output_too_large"})
    except BaseException:
        data = encode({"ok": False, "reason": "plugin_error"})
    try:
        connection.send_bytes(data)
    finally:
        connection.close()


def invoke(function, args, until, cancelled):
    # POSIX fork supports trusted caller-registered domain functions without
    # pickling user-supplied code. Only JSON results cross the return channel.
    context = multiprocessing.get_context("fork")
    parent, child = context.Pipe(duplex=False)
    process = context.Process(target=_entry, args=(child, function, args))
    started = time.monotonic()
    process.start()
    child.close()
    result = None
    try:
        while result is None:
            if cancelled():
                result = {"ok": False, "reason": "cancelled"}
            elif time.monotonic() >= until:
                result = {"ok": False, "reason": "deadline"}
            elif parent.poll(0.005):
                try:
                    import json
                    result = json.loads(parent.recv_bytes(MAX_BYTES))
                except (EOFError, OSError, ValueError):
                    result = {"ok": False, "reason": "plugin_error"}
            elif not process.is_alive():
                result = {"ok": False, "reason": "plugin_error"}
    finally:
        if process.is_alive():
            process.terminate()
        process.join(0.1)
        if process.is_alive():
            process.kill()
            process.join()
        parent.close()
    result["elapsed_ms"] = (time.monotonic() - started) * 1000
    return result
