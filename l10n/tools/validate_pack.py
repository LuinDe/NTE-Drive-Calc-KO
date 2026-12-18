# -*- coding: utf-8 -*-
"""Validate an NTE Drive Calc language pack exactly the way upstream 2.4.0 accepts or rejects it.

usage: python -I -B tools/validate_pack.py <pack.json> <zh-CN.json> [--mode both|install|load]
                                              [--as-name FILE_NAME] [--json REPORT.json] [--quiet]

Exit status: 0 = upstream would accept the pack, 1 = upstream would reject it,
             2 = usage error / unreadable or invalid base catalog.

Modes (default: both)
  install  Settings > 界面语言 > 导入文本补丁 (LocaleFiles.install, locale_files.py:119-133)
  load     the file copied by hand into <data root>/config/locales/ (LocaleFiles.load/available,
           locale_files.py:94-117); additionally requires the file name to be <locale>.json
  both     both of the above

Every violation is printed with its upstream error code, the message key / JSON location,
the reason and the upstream file:line the rule comes from.  Upstream itself stops at the
first error; this tool lists all of them and marks the one(s) upstream would report.
Environment-only checks (too_many_catalogs, invalid_path) are listed but not evaluated.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def _load_rules():
    """Load the sibling rules module by explicit path (works under python -I, no sys.path change)."""
    name = "nte_l10n_rules"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


R = _load_rules()


def _configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass


def format_violation(v, rules=R) -> str:
    where = v.where if v.where != "$" else "(file)"
    line = f" line {v.line}" if v.line else ""
    mark = "" if v.secondary else "  <- upstream reports this first"
    paths = "/".join(v.paths)
    return (f"REJECT [{v.code}] {where}{line}: {v.detail}\n"
            f"       rule {v.rule} ({paths}) - upstream {rules.rule_refs(v.rule)}{mark}")


def run(pack: str, base_path: str, mode: str = "both", as_name: str | None = None, quiet: bool = False,
        json_out: str | None = None) -> int:
    try:
        base = R.load_base(base_path)
    except R.BaseError as exc:
        print(f"ERROR base catalog: {exc}", file=sys.stderr)
        return 2
    result = R.validate_pack_file(pack, base, file_name=as_name)
    accepted = result.accepted(mode)
    if not quiet:
        print(f"pack : {result.pack_path} (as file name {result.file_name!r}); {result.size} bytes"
              + (f", sha256 {result.sha256[:16]}..." if result.sha256 else ""))
        known = f" = {base.known}" if base.known else " (not a known upstream base; check the version)"
        print(f"base : {base.path}; {base.locale} {len(base.messages)} messages; sha256 {base.sha256[:16]}...{known}")
        stats = result.stats
        if "messages" in stats:
            print(f"pack : locale={stats.get('locale')!r} display_name={stats.get('display_name')!r} "
                  f"messages={stats['messages']} known={stats['known_keys']} "
                  f"({stats['coverage_percent']}% of base), identical-to-zh={stats['identical_to_base']}, "
                  f"longest={stats['longest_message_chars']} chars")
        if result.serialized_size is not None:
            print(f"size : raw {result.size} / re-serialised {result.serialized_size} / limit {R.MAX_CATALOG_BYTES} bytes")
        print(f"mode : {mode}")
        for v in sorted(result.violations, key=lambda v: (v.stage, v.seq)):
            if mode != "both" and mode not in v.paths:
                continue
            print(format_violation(v))
        for path in ("install", "load"):
            first = result.first_error(path)
            label = "ACCEPTED" if first is None else f"REJECTED (first error: {first.code})"
            used = "" if (mode == "both" or mode == path) else " [not checked in this mode]"
            print(f"upstream {path:7s}: {label}{used}")
        print("not evaluated (environment): " + "; ".join(f"{k}: {v}" for k, v in R.ENVIRONMENT_RULES.items()))
    counted = [v for v in result.violations if mode == "both" or mode in v.paths]
    print(f"RESULT: {'ACCEPTED' if accepted else 'REJECTED'} ({len(counted)} violation(s), mode={mode})")
    if json_out:
        report = result.as_dict(mode)
        report["base"] = dict(path=base.path, sha256=base.sha256, messages=len(base.messages), known=base.known)
        report["environment_rules_not_evaluated"] = R.ENVIRONMENT_RULES
        Path(json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if accepted else 1


def main(argv=None) -> int:
    _configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pack", help="language pack JSON to check")
    parser.add_argument("base", help="base zh-CN.json of the target upstream version")
    parser.add_argument("--mode", choices=("both", "install", "load"), default="both")
    parser.add_argument("--as-name", help="judge the file as if it were named this (default: its real name)")
    parser.add_argument("--json", dest="json_out", help="write a machine-readable report here")
    parser.add_argument("--quiet", action="store_true", help="print only the RESULT line")
    args = parser.parse_args(argv)
    return run(args.pack, args.base, args.mode, args.as_name, args.quiet, args.json_out)


if __name__ == "__main__":
    raise SystemExit(main())
