"""Run the pinned stock CLI on an accepted systemd socket until its peer leaves."""

from __future__ import annotations

import hashlib
import os
import select
import subprocess
import sys
from pathlib import Path


def main() -> None:
    binary, digest = map(Path, sys.argv[1:])
    with binary.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != digest.read_text().strip():
            raise SystemExit("Antigravity CLI does not match its pinned digest")
    # systemd gives the stock CLI the socket directly. The supervisor watches
    # hangup independently of byte forwarding and systemd reaps the whole tree.
    with subprocess.Popen((str(binary), "acp", "--stdio", "--sandbox")) as child:
        try:
            pidfd = os.pidfd_open(child.pid)
            try:
                events = select.poll()
                events.register(0, select.POLLRDHUP | select.POLLHUP | select.POLLERR)
                events.register(pidfd, select.POLLIN)
                events.poll()
            finally:
                os.close(pidfd)
        finally:
            child.kill()


if __name__ == "__main__":
    main()
