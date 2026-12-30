"""Large Studio media requests. Keep stdlib JSON parsing and compact UTF-8 output."""
import json
import re
from io import BytesIO
from json import JSONEncoder
from json.encoder import encode_basestring

# With ensure_ascii=False only U+0000..001F, quote and backslash need JSON
# escaping. Every string is checked, including the data URI itself.
_ESCAPE = '"\\' + ''.join(map(chr, range(32)))
_CHUNK = 64 * 1024


def _eligible(payload):
    # Bound extra work before the first write. Large numeric arrays and tool
    # catalogues are faster with the stock encoder. Also avoid recursing into
    # untrusted nesting any further than ordinary chat messages require.
    pending = [(payload, 0)]
    remaining = 1024
    image = False
    while pending:
        value, depth = pending.pop()
        if isinstance(value, str):
            if (len(value) >= 4 * _CHUNK and value.startswith("data:")
                    and ";base64," in value[:256]):
                image = True
        elif isinstance(value, (list, dict)):
            if depth >= 64 or len(value) > remaining:
                return False
            remaining -= len(value)
            children = value.values() if isinstance(value, dict) else value
            pending.extend((child, depth + 1) for child in children)
    return image


class WireInfo:
    """Per request. Publish only after all borrowed ranges are validated."""
    skip84 = None
    detail85 = None
    active = False
    escaped = True
    simd84 = False
    history86 = False  # False, True (try scaffold), or "structural" for long text


def _history86(payload, placements):
    # Called only if the general walk ran out of budget. Identify the actual
    # owning JSON objects, never compare image bytes. Parsed trees have no
    # aliases. Do not descend into tools, control values or arbitrary arrays.
    if not isinstance(payload, dict) or len(payload) > 1024:
        return False
    owners = {id(obj) for obj, _, _ in placements}
    remaining = 16384
    for key in ("messages", "input"):
        items = payload.get(key)
        if not isinstance(items, list):
            continue
        if len(items) > remaining:
            return False
        remaining -= len(items)
        for item in items:
            if not isinstance(item, dict):
                return False
            owners.discard(id(item))
            owners.discard(id(item.get("image_url")))
            parts = item.get("content")
            if isinstance(parts, list):
                if len(parts) > remaining:
                    return False
                remaining -= len(parts)
                for part in parts:
                    if isinstance(part, dict):
                        owners.discard(id(part))
                        owners.discard(id(part.get("image_url")))
    return not owners


def _scaffold86(payload, images):
    # Run the standard encoder over the small side data once. Only the URL
    # bytes are borrowed. An injected default may itself contain a NUL or a
    # literal escape. In that case use the original structural writer.
    views = []

    def mark(value):
        if not isinstance(value, memoryview):
            raise TypeError("Unexpected media type")
        views.append(value)
        return "\0"

    data = json.dumps(payload, default=mark, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode()
    if len(views) != images or data.count(b"\\u0000") != images:
        return None
    parts = data.split(b"\\u0000")
    # Keep the quotes on the two sides of each view
    return [p for pair in zip(parts, views) for p in pair] + parts[-1:]


class WireBody:
    """A fixed-length, repeatable HTTP body. Borrow only immutable input ranges."""
    __slots__ = ("parts", "size", "images", "covered", "scaffold")

    def __init__(self, payload, images, covered, history=False):
        parts = _scaffold86(payload, images) if history is True else None
        self.scaffold = parts is not None
        if parts is None:
            parts = []
            side = bytearray()

            def append(data):
                if isinstance(data, memoryview):
                    parts.extend((bytes(side), data))
                    side.clear()
                else:
                    side.extend(data)

            encoder = JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            _emit(payload, append, encoder, None)
            parts.append(bytes(side))
        borrowed = parts[1::2]
        if (len(borrowed) != images or sum(map(len, borrowed)) != covered
                or any(type(view.obj) is not bytes for view in borrowed)):
            raise ValueError("Invalid media ranges")
        self.parts, self.size = tuple(parts), sum(map(len, parts))
        self.images, self.covered = images, covered

    def __len__(self):
        return self.size

    def __iter__(self):
        return iter(self.parts)


def _opaque_images(payload, images):
    # The bridge rewrites controls and tool catalogues. Only message bodies
    # and Responses input are opaque to it. No borrowed view may escape into
    # validation, equality checks for tools, defaults, or public callbacks.
    if not isinstance(payload, dict) or len(payload) > 1024:
        return False
    pending = [(v, 1, k in ("messages", "input")) for k, v in payload.items()]
    remaining = 1024 - len(payload)
    while pending:
        value, depth, opaque = pending.pop()
        if isinstance(value, memoryview):
            if not opaque:
                return False
            images -= 1
        elif isinstance(value, (list, dict)):
            if depth >= 64 or len(value) > remaining:
                return False
            remaining -= len(value)
            children = value.values() if isinstance(value, dict) else value
            pending.extend((child, depth + 1, opaque) for child in children)
    return images == 0


def encode_large(payload, raw, traced=None, *, literals=None):
    """Match the prior large-data-URI branch on fully validated JSON trees."""
    encoder = JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    fast = _eligible(payload)
    if not fast and raw.isascii() and b"\\u" not in raw:
        result = encoder.encode(payload).encode()
    else:
        with BytesIO() as data:
            if fast:
                _emit(payload, data.write, encoder, literals)
            else:
                for fragment in encoder.iterencode(payload):
                    data.write(fragment.encode())
            result = data.getvalue()
    if traced is not None:
        traced(result, "chunked" if fast else "fallback")
    return result


def _emit(value, write, encoder, literals):
    if isinstance(value, memoryview):
        write(b'"')
        write(value)
        write(b'"')
    elif isinstance(value, str):
        if len(value) < _CHUNK:
            write(encode_basestring(value).encode())
            return
        # Only the very same immutable string may use its validated bytes.
        # Keep a strong reference, so a replacement cannot recycle its id.
        literal = literals.get(id(value)) if literals else None
        if literal is not None and literal[0] is value:
            write(b'"')
            # Match the normal writer's buffer growth. A single huge write
            # followed by a quote may trigger another full-size allocation.
            span = literal[1]
            for i in range(0, len(span), _CHUNK):
                write(span[i:i + _CHUNK])
            write(b'"')
            return
        write(b'"')
        for i in range(0, len(value), _CHUNK):
            part = value[i:i + _CHUNK]
            if any(c in part for c in _ESCAPE):
                part = encode_basestring(part)[1:-1]
            write(part.encode())
        write(b'"')
    elif isinstance(value, dict):
        write(b'{')
        for i, (key, item) in enumerate(value.items()):
            if i:
                write(b',')
            _emit(key, write, encoder, literals)
            write(b':')
            _emit(item, write, encoder, literals)
        write(b'}')
    elif isinstance(value, list):
        write(b'[')
        for i, item in enumerate(value):
            if i:
                write(b',')
            _emit(item, write, encoder, literals)
        write(b']')
    else:
        write(encoder.encode(value).encode())


# Only object values under literal URL keys. Keep the quotes in the JSON
# document. Never remove structural characters, escapes or control bytes.
_URL = re.compile(br'"(?:url|image_url)"[ \t\r\n]*:[ \t\r\n]*"(data:image\\?/[A-Za-z0-9.+-]{1,48};base64,)')
_UNSAFE = (*range(32), ord('\\'))
_SIDE = 1 << 20


def _unsafe(raw, start, end):
    # Search all forbidden bytes while this slice is still in the CPU cache.
    block = 4 * _CHUNK
    for pos in range(start, end, block):
        stop = min(pos + block, end)
        if any(raw.find(c, pos, stop) >= 0 for c in _UNSAFE):
            return True
    return False


def _bind84(module):
    import ctypes as c
    test = module.OwnGufoAscii84
    test.argtypes = (c.c_char_p, c.c_size_t, c.c_size_t, c.c_size_t)
    test.restype = c.c_int
    return test


def _embedded84():
    # The packaged executable already hosts CPython. Never load a sidecar
    # or look in a search path. Plain Python and previous hosts use stdlib.
    import os
    if os.name == "nt":
        import ctypes as c
        try:
            current = c.WinDLL("kernel32", winmode=0x800).GetModuleHandleW
            current.argtypes = (c.c_wchar_p,)
            current.restype = c.c_void_p
            handle = current(None)
            if handle:
                return _bind84(c.WinDLL("OwnGufo", handle=handle))
        except (OSError, AttributeError, TypeError):
            pass
    return None


_SCAN84 = _embedded84()


def _span84(raw, a, b, wire):
    if wire and type(raw) is bytes and _SCAN84 is not None and len(raw) <= 128 << 20:
        if _SCAN84(raw, len(raw), a, b) != 1:
            return False
        wire.simd84 = True
        return True
    return not _unsafe(raw, a, b) and (not wire or all(
        raw[i:min(i+_CHUNK, b)].isascii() for i in range(a, b, _CHUNK)))


_BASE64_85 = re.compile(br"[A-Za-z0-9+/]+")
_CONTROL85 = re.compile(br"[\x00-\x1f]")
_HIGH85 = re.compile(br"[\x80-\xff]")


def _failure85(raw, a, b, fallback=None):
    if _CONTROL85.search(raw, a, b):
        return "control"
    if _HIGH85.search(raw, a, b):
        return "nonascii"
    if fallback:
        return fallback
    return "escape" if raw.find(b"\\", a, b) >= 0 else "scanner"


def _slash85(raw, a, b, wire, allowance):
    # The regex already validated the MIME prefix. Accept exactly the JSON
    # escape for slash. A doubled backslash, escaped quote, control, or any
    # other escape must still go through the ordinary JSON decoder.
    slashes = raw.count(br"\/", a, b)
    if not slashes:
        return None, _failure85(raw, a, b)
    if slashes > allowance:
        return None, "side"
    value = raw[a:b].translate(None, b"\\")
    # Each pair contains exactly one backslash and pairs cannot overlap.
    # An additional backslash (including a doubled escape) fails this check.
    if b - a - len(value) != slashes:
        return None, _failure85(raw, a, b)
    start = value.index(b",") + 1
    end = len(value)
    if value.endswith(b"=="):
        end -= 2
        pad = b"AQgw"
    elif value.endswith(b"="):
        end -= 1
        pad = b"AEIMQUYcgkosw048"
    else:
        pad = None
    if (end <= start or (len(value) - start) % 4
            or (pad and value[end-1] not in pad)
            or not _BASE64_85.fullmatch(value, start, end)):
        return None, _failure85(raw, a, b, "base64")
    if not _span84(value, 0, len(value), wire):
        return None, "scanner"
    return memoryview(value), None


def read_media(raw, unique, finite_number, *, literals=None, wire=None):
    """Parse UTF-8 bytes without widening a whole image to 2/4-byte Unicode.

    Every emitted URI must be printable ASCII without JSON escapes.
    Only the wire path may normalize slash escapes in strict Base64.
    The stdlib still parses all JSON structure and every other value. The
    ordinary interface restores strings before translation. On the internal
    wire path only, validated message images can remain views until send.
    None requests ordinary decoding. No cache survives this call.
    """
    if wire is not None:
        wire.detail85 = None if type(raw) is bytes else "mutable"
        wire.skip84 = None if type(raw) is bytes else "unsafe"
    if type(raw) is not bytes:
        wire = None

    def skip(reason, detail=None):
        if wire is not None:
            wire.skip84 = reason
            wire.detail85 = detail
        return None

    medium = wire is not None and (5 << 19) <= len(raw) <= (4 << 20)
    side = len(raw)//2 if medium else _SIDE
    minimum = (2 if medium else 4) * _CHUNK
    if (len(raw) < _SIDE or raw.find(b';', 0, side + 80) < 0
            or raw.find(b'"data:image', 0, side + 16) < 0
            or raw.find(b'url"', 0, side) < 0):
        return skip("missing")
    # Keep offsets only until the group qualifies. Small candidates expand
    # the search window but cannot displace any previously eligible ranges.
    ranges = []
    pos = covered = seen = extra = 0
    while match := _URL.search(raw, pos, covered + side + 80):
        if match.start() and raw[match.start() - 1] == 92:
            return skip("unsafe", "key_escape")
        seen += 1
        a = match.start(1)
        if seen > 64:
            return skip("limit")
        if a - covered > side:
            return skip("coverage", "side")
        b = raw.find(b'"', match.end())
        if b < 0:
            return skip("unsafe", "unterminated")
        pos = b + 1
        if b - a < minimum:
            if not medium or b - a < _CHUNK:
                continue
            extra += b - a
        ranges.append((a, b))
        covered += b - a
    if not seen:
        return skip("missing")
    if extra and len(raw) - (covered - extra) <= side:
        # Legacy range set already sufficient. In particular a small URL in
        # a tool, or a small escaped value, must not disable segmentation.
        ranges = [(a, b) for a, b in ranges if b - a >= minimum]
        covered -= extra
    if len(ranges) > 32:
        return skip("limit")
    if not ranges:
        return skip("coverage", "small")
    if len(raw) - covered > side or len(raw) - covered > len(raw)//2:
        return skip("coverage", "side")
    if covered < minimum * len(ranges):
        return skip("coverage", "average")

    parts, spans = [], {}
    view = memoryview(raw)
    offset = removed = 0
    for a, b in ranges:
        span = view[a:b]
        if not _span84(raw, a, b, wire):
            if wire is None:
                return None
            allowance = min(side, len(raw)//2) - (len(raw) - covered + removed)
            span, detail = _slash85(raw, a, b, wire, allowance)
            if detail == "side":
                return skip("coverage", detail)
            if detail:
                return skip("unsafe", detail)
            if len(span) < (_CHUNK if medium else minimum):
                return skip("coverage", "small")
            removed += b - a - len(span)
            if covered - removed < minimum * len(ranges):
                return skip("coverage", "average")
        # A literal NUL is invalid JSON. Its only valid spelling is \u0000.
        # Exclude it from every original fragment before inserting any marker.
        if raw.find(b'\\u0000', offset, a) >= 0:
            return skip("unsafe", "marker")
        slot = str(len(spans))
        spans['\0' + slot] = span
        parts.extend((view[offset:a], b'\\u0000' + slot.encode("ascii")))
        offset = b
    if raw.find(b'\\u0000', offset) >= 0:
        return skip("unsafe", "marker")
    covered -= removed
    parts.append(view[offset:])
    images = len(spans)
    validated, placements = {}, []

    def restore(pairs):
        obj = unique(pairs)
        for key in ("url", "image_url"):
            token = obj.get(key)
            if isinstance(token, str) and token.startswith('\0'):
                span = spans.pop(token, None)
                if span is None:
                    raise ValueError("Invalid media placement")
                if wire:
                    obj[key] = span
                    placements.append((obj, key, span))
                    continue
                obj[key] = value = str(span, "ascii")
                if literals is not None and type(raw) is bytes:
                    validated[id(value)] = (value, span)
        return obj

    try:
        compact = b"".join(parts)
        escaped = wire is not None and compact.count(b"\\u") != images
        decoded = compact.decode("utf-8")
        del compact
        payload = json.loads(decoded, object_pairs_hook=restore,
                             parse_float=finite_number, parse_constant=finite_number)
    except UnicodeDecodeError as error:
        # Valid non-ASCII within the URI must still follow the ordinary path.
        if error.encoding == "ascii":
            return None
        raise
    if spans:
        raise ValueError("Unconsumed media value")
    del decoded
    if wire:
        if removed:
            wire.detail85 = "normalized"
        opaque = _opaque_images(payload, images)
        wire.history86 = not opaque and _history86(payload, placements)
        # A long text plus a single non-BMP character can widen the whole
        # scaffold to four bytes per character. Stream these strings in chunks.
        if wire.history86 and medium and len(raw) - covered >= 8 * _CHUNK:
            wire.history86 = "structural"
    if wire and not (opaque or wire.history86):
        wire.skip84 = "placement"
        # The input is already validated. Restore at most 32 strings in
        # place. Re-parsing would retain two copies of a long text history.
        for obj, key, span in placements:
            obj[key] = value = str(span, "ascii")
            if literals is not None:
                validated[id(value)] = (value, span)
    elif wire:
        # Each borrowed range is free of backslashes. After replacing the
        # ranges, the inserted markers account for exactly one escape each.
        # Avoid searching the entire original document a second time.
        wire.escaped = escaped
        wire.active = True
    # Publish only after every span and the surrounding JSON passed validation.
    if literals is not None:
        literals.update(validated)
    return payload, images, covered
