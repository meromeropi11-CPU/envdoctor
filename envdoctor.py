#!/usr/bin/env python3
"""EnvDoctor - check your .env before it breaks production.

Compares .env against .env.example and flags missing variables, duplicates,
empty or placeholder values, malformed lines, and .env files that are not
covered by .gitignore (the classic key-leak setup). Values are never printed.
One file, zero dependencies, exit code for CI.
"""
from __future__ import annotations

import argparse
import base64
import fnmatch
import hashlib
import json
import re
import sys
import time
from pathlib import Path

VERSION = "0.1.0"

LICENSE_PUBLIC_MODULUS_HEX = "8804DF9D4F57AC972F6CA7E3C27B7261D38178B6B99BB73E221114583E983D5C56855CA87E02B1C511A83E016D941DA458214BE95EE043400019EE4C7EEB0A4C931C966ADF8216CA81CC6B9015303AC6E75BF81E5F6FB7C723C8747C04748F2985C0A3878C132CE0BE3CA5244160EE626A9F0E967D4BC3931251D1BA8C35A0F2661390A236FCF5358D55E4DDE255DE84DEC654D330BBEB2FBB47D80A39DAA8EAC549FF890F31FBC07E1C2CF70C349C9630598C32E265E91B799C32B2713167590430093F665402C361FB1A309073F5DEE57EE2454BBDA490F2AFD03D5904F2136331C830F08747F3BED0D2F60581F2EF733845EC9C382ECD00104053E506E727"
LICENSE_PUBLIC_EXPONENT = 65537
SUPPORT_URL = "https://github.com/meromeropi11-CPU/envdoctor"

KEY_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
PLACEHOLDERS = ("your-", "your_", "changeme", "placeholder", "example",
                "xxxx", "todo", "replace", "<", "dummy", "sample")


def _b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def verify_license(key: str) -> dict | None:
    try:
        payload_b64, signature_b64 = key.strip().split(".", 1)
        payload = _b64url_decode(payload_b64)
        signature = int.from_bytes(_b64url_decode(signature_b64), "big")
        modulus = int(LICENSE_PUBLIC_MODULUS_HEX, 16)
        if signature >= modulus:
            return None
        encoded = pow(signature, LICENSE_PUBLIC_EXPONENT, modulus).to_bytes(
            (modulus.bit_length() + 7) // 8, "big")
        digest_info = bytes.fromhex("3031300d060960864801650304020105000420")
        expected_tail = digest_info + hashlib.sha256(payload).digest()
        if not encoded.startswith(b"\x00\x01") or not encoded.endswith(expected_tail):
            return None
        padding = encoded[2:-len(expected_tail)]
        if not padding.endswith(b"\x00") or set(padding[:-1]) != {0xFF}:
            return None
        data = json.loads(payload)
        if data.get("plan") != "pro":
            return None
        if data.get("exp") is not None and data["exp"] < time.time():
            return None
        return data
    except Exception:
        return None


def parse_env(text: str) -> tuple[dict[str, str], list[dict]]:
    values: dict[str, str] = {}
    problems: list[dict] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = KEY_RE.match(line)
        if not match:
            problems.append({"level": "error", "kind": "malformed",
                             "line": lineno,
                             "message": f"line {lineno} is not KEY=value"})
            continue
        key, value = match.group(1), match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key in values:
            problems.append({"level": "warning", "kind": "duplicate",
                             "line": lineno, "key": key,
                             "message": f"{key} defined again at line {lineno} "
                                        "(last value wins)"})
        values[key] = value
    return values, problems


def gitignore_covers(root: Path, filename: str) -> bool:
    gitignore = root / ".gitignore"
    if not gitignore.exists():
        return False
    for raw in gitignore.read_text(errors="ignore").splitlines():
        pattern = raw.strip()
        if not pattern or pattern.startswith("#") or pattern.startswith("!"):
            continue
        if fnmatch.fnmatch(filename, pattern) or pattern in (".env*", "*.env"):
            return True
    return False


def check(root: Path, env_name: str = ".env",
          example_name: str = ".env.example") -> list[dict]:
    problems: list[dict] = []
    env_path = root / env_name
    example_path = root / example_name
    if not env_path.exists():
        return [{"level": "error", "kind": "missing-file",
                 "message": f"{env_name} not found"}]
    values, parse_problems = parse_env(env_path.read_text(errors="ignore"))
    problems.extend(parse_problems)

    if example_path.exists():
        expected, _ = parse_env(example_path.read_text(errors="ignore"))
        for key in expected:
            if key not in values:
                problems.append({"level": "error", "kind": "missing", "key": key,
                                 "message": f"{key} is in {example_name} but "
                                            f"missing from {env_name}"})
        for key in values:
            if key not in expected:
                problems.append({"level": "warning", "kind": "undocumented",
                                 "key": key,
                                 "message": f"{key} is not documented in "
                                            f"{example_name}"})
    else:
        problems.append({"level": "warning", "kind": "no-example",
                         "message": f"{example_name} not found; teammates "
                                    "cannot know which variables are required"})

    for key, value in values.items():
        if value == "":
            problems.append({"level": "warning", "kind": "empty", "key": key,
                             "message": f"{key} is empty"})
        elif any(marker in value.lower() for marker in PLACEHOLDERS):
            problems.append({"level": "error", "kind": "placeholder", "key": key,
                             "message": f"{key} still has a placeholder value"})

    if (root / ".git").exists() and not gitignore_covers(root, env_name):
        problems.append({"level": "error", "kind": "not-gitignored",
                         "message": f"{env_name} is not covered by .gitignore; "
                                    "one `git add .` leaks every secret in it"})
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="EnvDoctor .env checker")
    parser.add_argument("path", nargs="?", default=".", type=Path)
    parser.add_argument("--env", default=".env")
    parser.add_argument("--example", default=".env.example")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true",
                        help="Pro: warnings also fail (exit 1)")
    parser.add_argument("--license", default="")
    args = parser.parse_args(argv)

    if args.strict:
        import os
        key = args.license or os.environ.get("ENVDOCTOR_LICENSE", "")
        if verify_license(key) is None:
            print("Strict mode is a Pro feature ($19 launch / $29, one-time).",
                  file=sys.stderr)
            print(f"Details: {SUPPORT_URL}", file=sys.stderr)
            return 2

    problems = check(args.path, args.env, args.example)
    errors = [p for p in problems if p["level"] == "error"]
    if args.json:
        print(json.dumps({"version": VERSION, "problems": problems}, indent=2))
    elif problems:
        for problem in problems:
            mark = "ERROR" if problem["level"] == "error" else "warn "
            print(f"[{mark}] {problem['message']}")
        print(f"\n{len(errors)} error(s), {len(problems) - len(errors)} warning(s).")
    else:
        print("Environment looks healthy.")
    if errors or (args.strict and problems):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
