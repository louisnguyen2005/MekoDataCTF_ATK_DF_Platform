#!/usr/bin/env python3
"""Small bounded TCP-to-PTY bridge for the supplied interactive challenge binaries."""
import argparse
import errno
import os
import pty
import select
import signal
import socket
import socketserver
import subprocess
import threading
import time
import tty
from pathlib import Path


def bridge(connection, binary, cwd, timeout):
    master, slave = pty.openpty()
    tty.setraw(slave)
    process = subprocess.Popen(
        [str(binary)], stdin=slave, stdout=slave, stderr=slave, cwd=cwd,
        close_fds=True, start_new_session=True,
    )
    os.close(slave)
    deadline = time.monotonic() + timeout
    try:
        connection.settimeout(2.0)
        while time.monotonic() < deadline:
            if process.poll() is not None:
                ready, _, _ = select.select([master], [], [], 0.1)
                if not ready:
                    break
            ready, _, _ = select.select([connection, master], [], [], 0.25)
            if connection in ready:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                os.write(master, chunk)
            if master in ready:
                try:
                    chunk = os.read(master, 4096)
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        break
                    raise
                if not chunk:
                    break
                connection.sendall(chunk)
    except (ConnectionError, OSError, socket.timeout):
        pass
    finally:
        os.close(master)
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--cwd", required=True, type=Path)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--timeout", default=240, type=int)
    parser.add_argument("--max-connections", default=8, type=int)
    args = parser.parse_args()
    if not args.binary.is_file() or not args.cwd.is_dir() or not 1 <= args.timeout <= 600:
        parser.error("binary, working directory, or timeout is invalid")

    slots = threading.BoundedSemaphore(args.max_connections)

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            if not slots.acquire(blocking=False):
                self.request.sendall(b"busy\n")
                return
            try:
                bridge(self.request, args.binary.resolve(), args.cwd.resolve(), args.timeout)
            finally:
                slots.release()

    class Server(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
        block_on_close = False

    with Server((args.host, args.port), Handler) as server:
        server.serve_forever(poll_interval=0.5)


if __name__ == "__main__":
    main()
