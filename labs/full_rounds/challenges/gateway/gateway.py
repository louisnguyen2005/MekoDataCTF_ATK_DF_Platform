#!/usr/bin/env python3
"""Bounded fixed-destination TCP forwarding for isolated challenge containers."""
import argparse
import select
import socket
import socketserver
import threading
import time

MAX_LIFETIME = 300
MAX_CONNECTIONS = 48


def parse_forward(value):
    listen, separator, destination = value.partition("=")
    host, colon, port = destination.rpartition(":")
    if not separator or not listen.isdigit() or not colon or not port.isdigit() or not host:
        raise argparse.ArgumentTypeError("expected LISTEN_PORT=HOST:PORT")
    listen_port, target_port = int(listen), int(port)
    if not 1 <= listen_port <= 65535 or not 1 <= target_port <= 65535:
        raise argparse.ArgumentTypeError("port out of range")
    return listen_port, host, target_port


class ForwardServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    block_on_close = False

    def __init__(self, address, destination, slots):
        self.destination = destination
        self.slots = slots
        super().__init__(address, ForwardHandler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            request.close()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class ForwardHandler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            upstream = socket.create_connection(self.server.destination, timeout=3)
        except OSError:
            return
        with upstream:
            self.request.settimeout(3)
            peers = {self.request: upstream, upstream: self.request}
            reading = set(peers)
            deadline = time.monotonic() + MAX_LIFETIME
            while reading and time.monotonic() < deadline:
                try:
                    ready, _, _ = select.select(reading, [], [], 0.5)
                except (OSError, ValueError):
                    break
                for source in ready:
                    destination = peers[source]
                    try:
                        data = source.recv(65536)
                        if data:
                            destination.sendall(data)
                        else:
                            reading.discard(source)
                            try:
                                destination.shutdown(socket.SHUT_WR)
                            except OSError:
                                pass
                    except OSError:
                        return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forward", action="append", required=True, type=parse_forward)
    args = parser.parse_args()
    ports = [item[0] for item in args.forward]
    if len(ports) != len(set(ports)):
        parser.error("listen ports must be unique")

    slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
    servers = []
    for listen_port, host, target_port in args.forward:
        server = ForwardServer(("0.0.0.0", listen_port), (host, target_port), slots)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
    try:
        threading.Event().wait()
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
