"""Build main.py from engine_src.py: strip comments/docstrings (ast round-trip),
deflate, base85, wrap in a one-line self-extracting loader. Fails over 4096 bytes."""
import ast
import base64
import sys
import zlib

LIMIT = 4096


def minify(src):
    tree = ast.parse(src)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            b = n.body
            if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) and isinstance(b[0].value.value, str):
                del b[0]
                if not b:
                    b.append(ast.Pass())
    return ast.unparse(tree) + "\n"


def pack(code):
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    raw = c.compress(code.encode()) + c.flush()
    return base64.b85encode(raw)


def build(src_path="engine_src.py", out="main.py"):
    code = minify(open(src_path).read())
    payload = pack(code)
    main = b'import zlib,base64\nexec(zlib.decompress(base64.b85decode(b"' + payload + b'"),-15))\n'
    # round trip check: what main.py will exec is exactly the minified source
    assert zlib.decompress(base64.b85decode(payload), -15).decode() == code
    open(out, "wb").write(main)
    return len(code), len(main)


if __name__ == "__main__":
    n_code, n_main = build()
    print(f"minified source {n_code} bytes -> main.py {n_main} bytes (limit {LIMIT})")
    if n_main > LIMIT:
        sys.exit("main.py is over the limit: shorten engine_src.py")
