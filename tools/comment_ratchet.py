#!/usr/bin/env python3
import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tokenize
from pathlib import Path

BASELINE = ".comment-ratchet.json"

PY_SUFFIXES = {".py", ".pyi"}
JS_SUFFIXES = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}
SH_SUFFIXES = {".sh", ".bash"}

DIRECTIVE = re.compile(
    r"noqa|type:\s*ignore|pyright:|mypy:|pylint:|fmt:\s*(off|on|skip)|isort:|pragma:"
    r"|eslint-disable|eslint-enable|@ts-expect-error|@ts-ignore|@ts-nocheck|@ts-check"
    r"|prettier-ignore|biome-ignore|istanbul ignore|c8 ignore|v8 ignore|@jsx|@vitest-environment"
    r"|^///\s*<reference\b|shellcheck\s|^\s*-\*-.*-\*-\s*$"
)
LICENSE = re.compile(r"SPDX-License-Identifier|Copyright \(c\)|Copyright \d{4}|Licensed under", re.I)
ENCODING = re.compile(r"coding[:=]\s*[-\w.]+")
COMMENT_MESSAGE = (
    "Comments are banned here (the /delete-comment skill). Do not explain a workaround: "
    "fix its root cause, make the code say it through names and types, or file a card. "
    "A real decision goes to docs/adr/."
)


def kept(text, line_no):
    if line_no == 1 and text.startswith("#!"):
        return True
    if line_no <= 2 and ENCODING.search(text):
        return True
    return bool(DIRECTIVE.search(text) or LICENSE.search(text))


def python_lines(source):
    lines = set()
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.COMMENT and not kept(tok.string, tok.start[0]):
            lines.add(tok.start[0])
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                lines.update(range(body[0].lineno, body[0].end_lineno + 1))
    return lines


REGEX_PRECEDERS = set("(,=:[!&|?{};+-*%<>~^") | {""}
REGEX_KEYWORDS = {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw", "yield", "await"}


def js_lines(source):
    lines = set()
    i, n = 0, len(source)
    prev, word = "", ""
    stack = []

    def line_at(pos):
        return source.count("\n", 0, pos) + 1

    if source.startswith("#!"):
        end = source.find("\n")
        i = n if end == -1 else end
    while i < n:
        c = source[i]
        if c in " \t\r\n":
            i += 1
            continue
        if stack and stack[-1] == "tpl-expr" and c == "}":
            stack.pop()
            i = _template(source, i + 1, stack)
            prev, word = "`", ""
            continue
        if source.startswith("//", i) or source.startswith("/*", i):
            if source[i + 1] == "/":
                end = source.find("\n", i)
                end = n if end == -1 else end
            else:
                end = source.find("*/", i + 2)
                end = n if end == -1 else end + 2
            first = line_at(i)
            for offset, part in enumerate(source[i:end].split("\n")):
                if not kept(part, first + offset):
                    lines.add(first + offset)
            i = end
            continue
        if c in "'\"":
            j = i + 1
            while j < n and source[j] != c and source[j] != "\n":
                j += 2 if source[j] == "\\" else 1
            i = j + 1
            prev, word = c, ""
            continue
        if c == "`":
            i = _template(source, i + 1, stack)
            prev, word = "`", ""
            continue
        if c == "/" and (prev in REGEX_PRECEDERS or word in REGEX_KEYWORDS):
            j, in_class = i + 1, False
            while j < n and source[j] != "\n":
                ch = source[j]
                if ch == "\\":
                    j += 2
                    continue
                if ch == "[":
                    in_class = True
                elif ch == "]":
                    in_class = False
                elif ch == "/" and not in_class:
                    break
                j += 1
            i = j + 1
            while i < n and source[i].isalnum():
                i += 1
            prev, word = "/re", ""
            continue
        if c.isalnum() or c in "_$":
            j = i
            while j < n and (source[j].isalnum() or source[j] in "_$"):
                j += 1
            word = source[i:j]
            prev = "w"
            i = j
            continue
        if c == "{" and stack:
            stack.append("{")
        elif c == "}" and stack and stack[-1] == "{":
            stack.pop()
        prev, word = c, ""
        i += 1
    return lines


def _template(source, i, stack):
    n = len(source)
    while i < n:
        c = source[i]
        if c == "\\":
            i += 2
            continue
        if c == "`":
            return i + 1
        if source.startswith("${", i):
            stack.append("tpl-expr")
            return i + 2
        i += 1
    return n


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def shell_lines(source):
    lines = set()
    pending = []
    heredoc = None
    for line_no, text in enumerate(source.split("\n"), start=1):
        if heredoc is not None:
            if (text.lstrip("\t") if heredoc[1] else text) == heredoc[0]:
                heredoc = pending.pop(0) if pending else None
            continue
        quote = None
        i, n = 0, len(text)
        while i < n:
            c = text[i]
            if quote:
                if c == "\\" and quote == '"':
                    i += 2
                    continue
                if c == quote:
                    quote = None
            elif c == "\\":
                i += 2
                continue
            elif c in "'\"":
                quote = c
            elif c == "#" and (i == 0 or text[i - 1] in " \t;|&()"):
                if not kept(text[i:], line_no):
                    lines.add(line_no)
                break
            i += 1
        for match in HEREDOC.finditer(text):
            pending.append((match.group(2), text[match.start():match.start() + 3] == "<<-"))
        if pending:
            heredoc = pending.pop(0)
    return lines


def language(path, head):
    suffix = path.suffix
    if suffix in PY_SUFFIXES:
        return python_lines
    if suffix in JS_SUFFIXES:
        return js_lines
    if suffix in SH_SUFFIXES:
        return shell_lines
    if suffix == "" and head.startswith("#!"):
        first = head.split("\n", 1)[0]
        if "python" in first:
            return python_lines
        if "node" in first or "deno" in first or "bun" in first:
            return js_lines
        if re.search(r"\b(ba|z|da|k)?sh\b", first):
            return shell_lines
    return None


def count_file(path):
    try:
        source = Path(path).read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return 0
    counter = language(Path(path), source[:200])
    if counter is None:
        return 0
    try:
        return len(counter(source))
    except (SyntaxError, tokenize.TokenError, ValueError):
        return 0


def tracked_files(root):
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return [name for name in out.decode().split("\0") if name and (Path(root) / name).is_file()]


def counts(root):
    result = {}
    for name in tracked_files(root):
        number = count_file(Path(root) / name)
        if number:
            result[name] = number
    return dict(sorted(result.items()))


def load(root):
    path = Path(root) / BASELINE
    return json.loads(path.read_text()) if path.exists() else None


def save(root, data):
    (Path(root) / BASELINE).write_text(json.dumps(dict(sorted(data.items())), indent=1) + "\n")


def compare(baseline, current):
    grew = {f: (baseline.get(f, 0), n) for f, n in current.items() if n > baseline.get(f, 0)}
    shrank = {f: (n, current.get(f, 0)) for f, n in baseline.items() if current.get(f, 0) < n}
    return grew, shrank


def main(argv=None):
    parser = argparse.ArgumentParser(prog="comment_ratchet")
    parser.add_argument("command", choices=["check", "init", "tighten", "count"], nargs="?", default="check")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = args.root
    current = counts(root)
    if args.command == "count":
        for name, number in current.items():
            print(f"{number:6d} {name}")
        print(f"{sum(current.values()):6d} total")
        return 0
    baseline = load(root)
    if args.command == "init":
        if baseline is not None:
            print(f"{BASELINE} exists; use tighten")
            return 1
        save(root, current)
        print(f"wrote {BASELINE}: {sum(current.values())} comment lines in {len(current)} files")
        return 0
    if baseline is None:
        print(f"no {BASELINE}; run init")
        return 1
    grew, shrank = compare(baseline, current)
    for name, (before, after) in grew.items():
        print(f"{name}: {after} comment lines, allowed {before}")
    if grew:
        print(COMMENT_MESSAGE)
        return 1
    if args.command == "tighten":
        save(root, {f: n for f, n in current.items() if n})
        print(f"{BASELINE}: {sum(current.values())} comment lines in {len(current)} files")
        return 0
    if shrank:
        for name, (before, after) in shrank.items():
            print(f"{name}: {after} comment lines, baseline says {before}")
        print(f"Comments went down. Lock it in: python3 tools/comment_ratchet.py tighten, and commit {BASELINE}.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
