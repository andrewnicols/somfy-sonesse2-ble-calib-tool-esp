"""Minimal CBOR codec for Somfy config files, plus the pretty-printer used by
`config read`.

Somfy config files are a top-level map where each value is
``[current_value, metadata]`` and metadata is a map with one-letter keys:
``w`` writable, ``l``/``h`` range, ``u`` unit, ``e`` enum, ``i`` initial.
"""

from __future__ import annotations

import struct
from typing import Any, Iterator, Optional


class CBORError(ValueError):
    pass


class Truncated(CBORError):
    pass


class Undefined:
    def __repr__(self) -> str:
        return "undefined"


UNDEFINED = Undefined()

_BREAK = object()


class Decoder:
    def __init__(self, data: bytes):
        self.data = bytes(data)
        self.pos = 0

    def _take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise Truncated(f"need {n} bytes at offset {self.pos}, have {len(self.data) - self.pos}")
        b = self.data[self.pos:self.pos + n]
        self.pos += n
        return b

    def _arg(self, info: int) -> Optional[int]:
        if info < 24:
            return info
        if info == 24:
            return self._take(1)[0]
        if info == 25:
            return int.from_bytes(self._take(2), "big")
        if info == 26:
            return int.from_bytes(self._take(4), "big")
        if info == 27:
            return int.from_bytes(self._take(8), "big")
        if info == 31:
            return None  # indefinite length
        raise CBORError(f"reserved additional info {info} at offset {self.pos - 1}")

    def peek_major(self) -> Optional[int]:
        return self.data[self.pos] >> 5 if self.pos < len(self.data) else None

    def at_end(self) -> bool:
        return self.pos >= len(self.data)

    def decode(self) -> Any:
        v = self._decode()
        if v is _BREAK:
            raise CBORError("unexpected break")
        return v

    def _decode(self) -> Any:
        ib = self._take(1)[0]
        major, info = ib >> 5, ib & 0x1F
        if major == 7:
            return self._simple(info)
        n = self._arg(info)
        if major == 0:
            return n
        if major == 1:
            return -1 - n
        if major in (2, 3):
            if n is None:
                chunks = []
                while True:
                    c = self._decode()
                    if c is _BREAK:
                        break
                    chunks.append(c)
                return (b"" if major == 2 else "").join(chunks)
            raw = self._take(n)
            return raw if major == 2 else raw.decode("utf-8", errors="replace")
        if major == 4:
            return list(self.iter_array(n))
        if major == 5:
            return dict(self.iter_map(n))
        if major == 6:
            return self.decode()  # ignore tags, return tagged value
        raise CBORError(f"bad major type {major}")

    def iter_array(self, n: Optional[int]) -> Iterator[Any]:
        if n is None:
            while True:
                v = self._decode()
                if v is _BREAK:
                    return
                yield v
        else:
            for _ in range(n):
                yield self.decode()

    def iter_map(self, n: Optional[int]) -> Iterator[tuple]:
        if n is None:
            while True:
                k = self._decode()
                if k is _BREAK:
                    return
                yield _hashable(k), self.decode()
        else:
            for _ in range(n):
                k = self.decode()
                yield _hashable(k), self.decode()

    def map_header(self) -> Optional[int]:
        """Consume a map header and return its length (None = indefinite)."""
        ib = self._take(1)[0]
        if ib >> 5 != 5:
            raise CBORError("top level is not a map")
        return self._arg(ib & 0x1F)

    def _simple(self, info: int) -> Any:
        if info == 20:
            return False
        if info == 21:
            return True
        if info == 22:
            return None
        if info == 23:
            return UNDEFINED
        if info == 24:
            return f"simple({self._take(1)[0]})"
        if info == 25:
            return _half_float(self._take(2))
        if info == 26:
            return struct.unpack(">f", self._take(4))[0]
        if info == 27:
            return struct.unpack(">d", self._take(8))[0]
        if info == 31:
            return _BREAK
        return f"simple({info})"


def _hashable(k: Any) -> Any:
    if isinstance(k, list):
        return tuple(k)
    if isinstance(k, dict):
        return tuple(k.items())
    return k


def _half_float(b: bytes) -> float:
    h = int.from_bytes(b, "big")
    sign = -1.0 if h & 0x8000 else 1.0
    exp = (h >> 10) & 0x1F
    frac = h & 0x3FF
    if exp == 0:
        return sign * frac * 2.0 ** -24
    if exp == 31:
        return sign * float("inf") if frac == 0 else float("nan")
    return sign * (1 + frac / 1024.0) * 2.0 ** (exp - 15)


def loads(data: bytes) -> Any:
    d = Decoder(data)
    v = d.decode()
    return v


# ─── Encoding ─────────────────────────────────────────────────────

def _head(major: int, n: int) -> bytes:
    if n < 24:
        return bytes([(major << 5) | n])
    if n < 0x100:
        return bytes([(major << 5) | 24, n])
    if n < 0x10000:
        return bytes([(major << 5) | 25]) + n.to_bytes(2, "big")
    if n < 0x100000000:
        return bytes([(major << 5) | 26]) + n.to_bytes(4, "big")
    return bytes([(major << 5) | 27]) + n.to_bytes(8, "big")


def dumps(v: Any) -> bytes:
    if v is False:
        return b"\xf4"
    if v is True:
        return b"\xf5"
    if v is None:
        return b"\xf6"
    if isinstance(v, int):
        return _head(0, v) if v >= 0 else _head(1, -1 - v)
    if isinstance(v, float):
        return b"\xfb" + struct.pack(">d", v)
    if isinstance(v, str):
        b = v.encode("utf-8")
        return _head(3, len(b)) + b
    if isinstance(v, (bytes, bytearray)):
        return _head(2, len(v)) + bytes(v)
    if isinstance(v, (list, tuple)):
        return _head(4, len(v)) + b"".join(dumps(x) for x in v)
    if isinstance(v, dict):
        return _head(5, len(v)) + b"".join(dumps(k) + dumps(x) for k, x in v.items())
    raise TypeError(f"can't CBOR-encode {type(v).__name__}")


def parse_cli_value(text: str) -> Any:
    """CLI value -> Python value, same rules as the ESP32 firmware:
    true/false/null, unsigned decimal -> int, anything else -> string."""
    t = text.strip()
    if t == "true":
        return True
    if t == "false":
        return False
    if t == "null":
        return None
    if t.isdigit():
        return int(t)
    return t


def config_set_payload(key: str, value: Any) -> bytes:
    """TaHoma Pro wraps values in a one-element array: {"Key": [value]}."""
    return dumps({key: [value]})


# ─── Pretty printing (matches the firmware's `config read` output) ──

def fmt_scalar(v: Any) -> str:
    if v is True:
        return "true"
    if v is False:
        return "false"
    if v is None:
        return "null"
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, (bytes, bytearray)):
        return "h'" + bytes(v).hex().upper() + "'"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def fmt_value(v: Any) -> str:
    """Compact one-line rendering for nested values."""
    if isinstance(v, list):
        if len(v) > 2:
            return f"[{len(v)} items]"
        return "[" + ", ".join(fmt_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return f"{{map:{len(v)}}}"
    return fmt_scalar(v)


def fmt_meta(meta: dict) -> tuple[str, Optional[str]]:
    """-> (inline annotation, enum line or None)."""
    parts = "writable" if meta.get("w") is True else "read-only"
    lo, hi = meta.get("l"), meta.get("h")
    if lo is not None and hi is not None:
        parts += f", {lo}-{hi}"
    unit = meta.get("u")
    if unit:
        parts += f" {unit}"
    enum = meta.get("e")
    enum_line = ", ".join(str(x) for x in enum) if isinstance(enum, list) and enum else None
    return f"({parts})", enum_line


def format_entry(key: Any, value: Any) -> list[str]:
    if isinstance(value, list) and len(value) == 2 and isinstance(value[1], dict):
        annot, enum_line = fmt_meta(value[1])
        lines = [f"{key}: {fmt_value(value[0])} {annot}"]
        if enum_line:
            lines.append(f"       enum: {enum_line}")
        return lines
    return [f"{key}: {fmt_value(value)}"]


def format_config(data: bytes) -> tuple[list[str], int]:
    """Decode a config file and return (lines, undecoded_trailing_bytes).

    Decodes the top-level map entry by entry so a truncated file still shows
    everything up to the point where it was cut off.
    """
    lines: list[str] = []
    d = Decoder(data)
    start = 0
    try:
        if d.peek_major() != 5:
            v = d.decode()
            lines.append(fmt_value(v))
            return lines, len(data) - d.pos
        n = d.map_header()
        count = 0
        while n is None or count < n:
            start = d.pos
            k = d._decode()
            if k is _BREAK:
                break
            v = d.decode()
            lines.extend(format_entry(k, v))
            count += 1
    except Truncated:
        d.pos = start  # bytes of the partial entry count as undecoded
        lines.append("(truncated)")
    except CBORError as e:
        lines.append(f"(decode error: {e})")
    return lines, len(data) - d.pos
