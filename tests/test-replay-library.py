"""Exercise the built 64-bit replay library with normal monsters and no zone script."""
import ctypes as c
import hashlib
import json
from pathlib import Path
import struct
import sys

spec = json.loads((Path(__file__).resolve().parents[1] / "rules408.lock").read_text())
lib = c.CDLL(str(Path(sys.argv[1]).resolve()))
word, ptr, byte = c.c_uint32, c.c_void_p, c.c_uint8
log = []
scripts = []
stub = c.create_string_buffer(b"Auxiliary = { PreloadUds = function() end }")

def api(name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, args
    return f

@c.CFUNCTYPE(ptr, c.c_char_p, c.POINTER(c.c_int))
def script(name, length):
    scripts.append(name)
    length[0] = len(stub.value)
    return c.addressof(stub)

@c.CFUNCTYPE(word, word, c.POINTER(word))
def card(code, data):
    # card_data begins with code, alias and 16 uint16 setcodes.
    data[0], data[10] = code, 0x11  # normal monster
    return 0

@c.CFUNCTYPE(word, ptr, word)
def report(handle, level):
    msg = c.create_string_buffer(1024)
    api("get_log_message", None, ptr, ptr)(handle, msg)
    log.append(msg.value)
    return 0

api("set_card_reader", None, ptr)(card)
api("set_script_reader", None, ptr)(script)
api("set_message_handler", None, ptr)(report)
create = api("create_duel_v2", ptr, ptr)
single = api("create_duel", ptr, word)
add = api("new_card", None, ptr, word, byte, byte, byte, byte, byte)
info = api("set_player_info", None, ptr, c.c_int, c.c_int, c.c_int, c.c_int)
start = api("start_duel", None, ptr, word)
process = api("process", word, ptr)
message = api("get_message", c.c_int, ptr, ptr)
count = api("query_field_count", c.c_int, ptr, byte, byte)
end = api("end_duel", None, ptr)

def seed(flags, version=1):
    data = bytes.fromhex(spec["entropy"]) + bytes([version, flags])
    tag = hashlib.sha256(spec["prefix"].encode("ascii") + data).digest()[:10]
    if flags < 4 and version == 1:
        assert tag.hex() == spec["tags"][flags]
    return data + tag

def play(data, expected, opt=0x50600, draw=1):
    log.clear()
    scripts.clear()
    handle = single(42) if data is None else create((word * 8)(*struct.unpack("<8I", data)))
    buf = c.create_string_buffer(65536)
    try:
        for p in range(2):
            info(handle, p, 8000, 5, draw)
            for code in range(100, 140):
                add(handle, code, p, p, 1, 0, 8)
        start(handle, opt)
        disabled = False
        for _ in range(2000):
            result = process(handle)
            size = message(handle, buf)
            msg = buf.raw[:size]
            if expected is None:
                assert result & 0x20000000 and msg == b"\x01" and any(b"Unsupported 408" in m for m in log), (result, msg, log)
                return
            assert not log and msg[:1] != b"\x01", (log, msg)
            if msg[:1] == b"\x38":
                disabled = int.from_bytes(msg[1:5], "little") & 0x600060 == 0x600060
            if msg[:1] == b"\x0b":
                extra = draw if expected & 1 or opt >> 16 < 3 else 0
                assert [count(handle, p, 2) for p in range(2)] == [5 + extra, 5]
                assert disabled == bool(expected & 2), (expected, disabled)
                return
            if msg[:1] == b"\x10":  # MSG_SELECT_CHAIN, pass priority
                api("set_responsei", None, ptr, c.c_int)(handle, -1)
                continue
            assert not result & 0x30000000, (result, msg)
        raise AssertionError("no first main phase")
    finally:
        end(handle)
        assert not any(name.endswith(b"special.lua") for name in scripts), scripts

for f in (3, 0, 2, 1):
    play(seed(f), f)
for options in (0x50000, 0x50200, 0x50400, 0x50600):
    play(bytes(32), 0, options)
play(None, 0)
play(seed(3), 3, 0x50000, 0)
play(seed(3), 3, 0x20000)
play(seed(3)[:-1] + b"\x00", 0)
play(seed(4), None)
play(seed(3, 2), None)
play(bytes(range(32)), 0)
print("YRP2 library passed: four flags, official bits, YRP1, DR0, MR2, damaged and unsupported seeds")
