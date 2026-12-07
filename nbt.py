import gzip
import io
import json
import struct
import sys


TAG_END = 0
TAG_BYTE = 1
TAG_SHORT = 2
TAG_INT = 3
TAG_LONG = 4
TAG_FLOAT = 5
TAG_DOUBLE = 6
TAG_BYTE_ARRAY = 7
TAG_STRING = 8
TAG_LIST = 9
TAG_COMPOUND = 10
TAG_INT_ARRAY = 11
TAG_LONG_ARRAY = 12


def _read_str(buf):
    ln = struct.unpack(">H", buf.read(2))[0]
    return buf.read(ln).decode("utf-8", "replace")


def _write_str(buf, s):
    raw = s.encode("utf-8")
    buf.write(struct.pack(">H", len(raw)))
    buf.write(raw)


def _read_payload(tag, buf):
    if tag == TAG_BYTE:
        return ("b", struct.unpack(">b", buf.read(1))[0])
    if tag == TAG_SHORT:
        return ("s", struct.unpack(">h", buf.read(2))[0])
    if tag == TAG_INT:
        return ("i", struct.unpack(">i", buf.read(4))[0])
    if tag == TAG_LONG:
        return ("l", struct.unpack(">q", buf.read(8))[0])
    if tag == TAG_FLOAT:
        return ("f", struct.unpack(">f", buf.read(4))[0])
    if tag == TAG_DOUBLE:
        return ("d", struct.unpack(">d", buf.read(8))[0])
    if tag == TAG_BYTE_ARRAY:
        n = struct.unpack(">i", buf.read(4))[0]
        return ("ba", list(struct.unpack(f">{n}b", buf.read(n))))
    if tag == TAG_STRING:
        return ("str", _read_str(buf))
    if tag == TAG_LIST:
        sub_tag = struct.unpack(">B", buf.read(1))[0]
        n = struct.unpack(">i", buf.read(4))[0]
        return ("list", sub_tag, [_read_payload(sub_tag, buf) for _ in range(max(0, n))])
    if tag == TAG_COMPOUND:
        out = {}
        while True:
            t = struct.unpack(">B", buf.read(1))[0]
            if t == TAG_END:
                break
            name = _read_str(buf)
            out[name] = _read_payload(t, buf)
        return ("comp", out)
    if tag == TAG_INT_ARRAY:
        n = struct.unpack(">i", buf.read(4))[0]
        return ("ia", list(struct.unpack(f">{n}i", buf.read(4 * n))))
    if tag == TAG_LONG_ARRAY:
        n = struct.unpack(">i", buf.read(4))[0]
        return ("la", list(struct.unpack(f">{n}q", buf.read(8 * n))))
    raise ValueError(f"unknown nbt tag {tag}")


TYPE_TO_ID = {
    "b": TAG_BYTE, "s": TAG_SHORT, "i": TAG_INT, "l": TAG_LONG,
    "f": TAG_FLOAT, "d": TAG_DOUBLE, "ba": TAG_BYTE_ARRAY,
    "str": TAG_STRING, "list": TAG_LIST, "comp": TAG_COMPOUND,
    "ia": TAG_INT_ARRAY, "la": TAG_LONG_ARRAY,
}


def _write_payload(node, buf):
    kind = node[0]
    if kind == "b":
        buf.write(struct.pack(">b", node[1]))
    elif kind == "s":
        buf.write(struct.pack(">h", node[1]))
    elif kind == "i":
        buf.write(struct.pack(">i", node[1]))
    elif kind == "l":
        buf.write(struct.pack(">q", node[1]))
    elif kind == "f":
        buf.write(struct.pack(">f", node[1]))
    elif kind == "d":
        buf.write(struct.pack(">d", node[1]))
    elif kind == "ba":
        buf.write(struct.pack(">i", len(node[1])))
        if node[1]:
            buf.write(struct.pack(f">{len(node[1])}b", *node[1]))
    elif kind == "str":
        _write_str(buf, node[1])
    elif kind == "list":
        _, sub_tag, items = node
        buf.write(struct.pack(">Bi", sub_tag, len(items)))
        for it in items:
            _write_payload(it, buf)
    elif kind == "comp":
        for k, v in node[1].items():
            buf.write(struct.pack(">B", TYPE_TO_ID[v[0]]))
            _write_str(buf, k)
            _write_payload(v, buf)
        buf.write(b"\x00")
    elif kind == "ia":
        buf.write(struct.pack(">i", len(node[1])))
        if node[1]:
            buf.write(struct.pack(f">{len(node[1])}i", *node[1]))
    elif kind == "la":
        buf.write(struct.pack(">i", len(node[1])))
        if node[1]:
            buf.write(struct.pack(f">{len(node[1])}q", *node[1]))


def load_nbt(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    buf = io.BytesIO(raw)
    root_tag = struct.unpack(">B", buf.read(1))[0]
    if root_tag != TAG_COMPOUND:
        raise ValueError("root must be TAG_Compound")
    root_name = _read_str(buf)
    return root_name, _read_payload(TAG_COMPOUND, buf)


def save_nbt(path, root_name, root_node, compress=True):
    buf = io.BytesIO()
    buf.write(struct.pack(">B", TAG_COMPOUND))
    _write_str(buf, root_name)
    _write_payload(root_node, buf)
    raw = buf.getvalue()
    if compress:
        raw = gzip.compress(raw)
    with open(path, "wb") as f:
        f.write(raw)


def to_plain(node):
    kind = node[0]
    if kind == "comp":
        return {k: to_plain(v) for k, v in node[1].items()}
    if kind == "list":
        return [to_plain(x) for x in node[2]]
    return node[1]


def set_by_path(root_node, dot_path, raw_val):
    parts = dot_path.split(".")
    cur = root_node
    for p in parts[:-1]:
        if cur[0] != "comp" or p not in cur[1]:
            raise KeyError(f"missing key {p}")
        cur = cur[1][p]
    key = parts[-1]
    if cur[0] != "comp" or key not in cur[1]:
        raise KeyError(f"missing key {key}")
    old = cur[1][key]
    t = old[0]
    if t in ("b", "s", "i", "l"):
        cur[1][key] = (t, int(raw_val))
    elif t in ("f", "d"):
        cur[1][key] = (t, float(raw_val))
    elif t == "str":
        cur[1][key] = ("str", str(raw_val))
    else:
        raise ValueError(f"cannot overwrite {t} directly")


def main():
    if len(sys.argv) < 2:
        print("usage: nbt.py <file.dat> [set <path.to.tag> <value> [out.dat]]")
        return 1
    path = sys.argv[1]
    name, node = load_nbt(path)
    if len(sys.argv) >= 5 and sys.argv[2] == "set":
        set_by_path(node, sys.argv[3], sys.argv[4])
        out = sys.argv[5] if len(sys.argv) > 5 else path
        save_nbt(out, name, node)
        print(f"updated {sys.argv[3]} = {sys.argv[4]} -> {out}")
        return 0
    print(json.dumps({"root": name, "data": to_plain(node)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
