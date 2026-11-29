"""Relay an agent's MCP stdio to one app-owned Unix socket."""

from __future__ import annotations

import os
import selectors
import socket
import sys


def main() -> None:
    with socket.socket(socket.AF_UNIX) as client, selectors.DefaultSelector() as ready:
        client.connect(sys.argv[1])
        ready.register(0, selectors.EVENT_READ)
        ready.register(client, selectors.EVENT_READ)
        while True:
            for key, _ in ready.select():
                if key.fd == 0:
                    data = os.read(0, 65536)
                    if data:
                        client.sendall(data)
                    else:
                        ready.unregister(0)
                        client.shutdown(socket.SHUT_WR)
                else:
                    data = client.recv(65536)
                    if not data:
                        return
                    sys.stdout.buffer.write(data)
                    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
