"""UTF-8 writer for large, already validated Studio JSON objects."""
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


def encode_large(payload, raw, traced=None):
    """Match the prior large-data-URI branch on fully validated JSON trees."""
    encoder = JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    fast = _eligible(payload)
    if not fast and raw.isascii() and b"\\u" not in raw:
        result = encoder.encode(payload).encode()
    else:
        with BytesIO() as data:
            if fast:
                _emit(payload, data.write, encoder)
            else:
                for fragment in encoder.iterencode(payload):
                    data.write(fragment.encode())
            result = data.getvalue()
    if traced is not None:
        traced(result, "chunked" if fast else "fallback")
    return result


def _emit(value, write, encoder):
    if isinstance(value, str):
        if len(value) < _CHUNK:
            write(encode_basestring(value).encode())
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
            _emit(key, write, encoder)
            write(b':')
            _emit(item, write, encoder)
        write(b'}')
    elif isinstance(value, list):
        write(b'[')
        for i, item in enumerate(value):
            if i:
                write(b',')
            _emit(item, write, encoder)
        write(b']')
    else:
        write(encoder.encode(value).encode())
