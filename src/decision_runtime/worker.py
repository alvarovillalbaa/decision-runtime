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
import threading
import time

from .trace import encode

MAX_BYTES = 65536


def _denied(*args, **kwargs):
    raise PermissionError("worker_io_denied")


def _entry(connection, function, args):
    try:
        parent_pid = os.getppid()
        def watch_parent():
            while True:
                time.sleep(0.05)
                if os.getppid() != parent_pid:
                    os._exit(70)
        threading.Thread(target=watch_parent, daemon=True).start()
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
    # Spawn avoids inheriting a multithreaded parent's locks. Plugins must be
    # importable registered Python callables. Only JSON results return.
    context = multiprocessing.get_context("spawn")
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
