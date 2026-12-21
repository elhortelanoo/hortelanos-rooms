#!/usr/bin/env python3
"""Read gDailyMaxTeamDump from a running mGBA GDB server."""
import socket
import sys
import time
import os

SEED = int(sys.argv[1])
ADDRESS = int(sys.argv[2], 0)
SIZE = int(sys.argv[3], 0)
ARCHIVE_ADDRESS = int(sys.argv[4], 16) if len(sys.argv) > 4 else None
HOST = sys.argv[5] if len(sys.argv) > 5 else "127.0.0.1"
PORT = int(sys.argv[6]) if len(sys.argv) > 6 else 2345

sock = socket.create_connection((HOST, PORT), timeout=10)
sock.settimeout(10)


def recv_packet():
    data = bytearray()
    while True:
        ch = sock.recv(1)
        if not ch:
            raise RuntimeError("GDB connection closed")
        if ch == b"$":
            break
    while True:
        ch = sock.recv(1)
        if ch == b"#":
            break
        data.extend(ch)
    checksum = sock.recv(2)
    expected = sum(data) & 0xFF
    if int(checksum, 16) != expected:
        raise RuntimeError("Invalid GDB packet checksum")
    sock.sendall(b"+")
    return data.decode("ascii")


def send_packet(payload):
    raw = payload.encode("ascii")
    sock.sendall(b"$" + raw + b"#" + f"{sum(raw) & 0xFF:02x}".encode())
    ack = sock.recv(1)
    if ack != b"+":
        raise RuntimeError(f"GDB packet not acknowledged: {ack!r}")
    return recv_packet()


def interrupt():
    sock.sendall(b"\x03")
    return recv_packet()


def continue_target():
    sock.sendall(b"$c#63")
    ack = sock.recv(1)
    if ack != b"+":
        raise RuntimeError(f"GDB continue not acknowledged: {ack!r}")


try:
    # Stop any running frame, then let the daily boot create the player party.
    before = interrupt()
    if os.environ.get("GDB_DUMP_TRACE"):
        print(f"GDB initial stop: {before}", file=sys.stderr)
    continue_target()
    time.sleep(10)
    after = interrupt()
    if os.environ.get("GDB_DUMP_TRACE"):
        print(f"GDB stop after boot: {after}", file=sys.stderr)
        print(f"GDB registers: {send_packet('g')}", file=sys.stderr)
    data = bytearray()
    for offset in range(0, SIZE, 128):
        count = min(128, SIZE - offset)
        reply = send_packet(f"m{ADDRESS + offset:x},{count:x}")
        if reply.startswith("E") or len(reply) != count * 2:
            raise RuntimeError(f"GDB memory read failed at {ADDRESS + offset:#x}: {reply[:80]}")
        data.extend(bytes.fromhex(reply))
    print(f"SEED {SEED}")
    words = [int.from_bytes(data[i : i + 4], "little") for i in range(0, SIZE, 4)]
    print(" " + " ".join(f"0x{word:08x}" for word in words))
    if ARCHIVE_ADDRESS is not None:
        archive = bytearray()
        archive_size = 1300
        for offset in range(0, archive_size, 128):
            count = min(128, archive_size - offset)
            reply = send_packet(f"m{ARCHIVE_ADDRESS + offset:x},{count:x}")
            if reply.startswith("E") or len(reply) != count * 2:
                raise RuntimeError(f"GDB archive read failed at {ARCHIVE_ADDRESS + offset:#x}: {reply[:80]}")
            archive.extend(bytes.fromhex(reply))
        print("ARCHIVE " + archive.hex())
    send_packet("D")
finally:
    sock.close()
