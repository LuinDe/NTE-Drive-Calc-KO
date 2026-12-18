# -*- coding: utf-8 -*-
"""Re-key a language pack to a new upstream zh-CN catalog, using the Chinese source text as identity.

usage: python -I -B tools/keymigrate.py <old zh-CN.json> <new zh-CN.json> <old pack.json> <new pack out.json>
           [--report REPORT.json] [--ambiguous similar-key|skip] [--keep-stale] [--no-param-rename]
           [--no-copy] [--max-print N] [--fail-on-loss]

Upstream names bulk-registered strings auto.<module>.<function>.<t|f|-><sha1(zh text)[:8]> (5126 of
5127 auto.* keys in 2.4.0 end in a sha1 prefix of their own text; analysis_core.<text|template>.t<sha1[:10]>,
tools/i18n/sync_analysis_core_texts.py:110-112), so moving code renames keys while the zh text stays the
same (see I18N.md:86-89 for the key families).  For every key of the NEW catalog, in order:

  1 kept              same key, same zh text in old and new catalog -> translation kept
  1b kept_unverified  key absent from the OLD catalog but present in the pack and the new catalog with
                      matching parameters -> kept (reported)
  2 rekeyed           the new zh text equals the old zh text of translated key(s) that no longer exist
                      -> that translation (several old keys with different translations = ambiguous:
                      resolved by key similarity with --ambiguous similar-key (default) or left
                      untranslated with skip)
    copied            same, but the source key still exists (a new key repeating an existing sentence;
                      upstream: one zh sentence = one translation, I18N.md:78) - disable with --no-copy
  3 params_renamed    same text up to {name} renames (matched by placeholder position) -> translation
                      with its placeholders renamed (copied_params when the source key still exists;
                      disable with --no-param-rename)
  4 stale             same key but the zh text changed -> dropped (or kept with --keep-stale when the
                      parameters still match); listed for re-translation with the old translation

Old pack entries that end up nowhere are reported as dropped (key removed and its zh text gone,
stale, unknown key, invalid value/parameters) with fuzzy suggestions among new keys that received
no translation.  The output is written in upstream's own install serialisation
(json.dumps(..., ensure_ascii=False, indent=2) + "\\n", src/integrations/preferences/locale_files.py:129),
messages in new catalog order, header copied from the old pack, and is re-validated with validate_pack's rules.

Exit status: 0 written and valid, 1 written but fails upstream validation, 2 usage/input error,
             3 with --fail-on-loss when anything was dropped, left ambiguous or stale.
"""
from __future__ import annotations

import argparse
import difflib
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from string import Formatter


def _load_rules():
    name = "nte_l10n_rules"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


R = _load_rules()


def shape(text: str) -> tuple[str, list[str]] | None:
    """Text with each distinct {name} replaced by {#i} (first-appearance order) + that order."""
    try:
        parts = list(Formatter().parse(text))
    except ValueError:
        return None
    order: dict[str, int] = {}
    out = []
    for literal, fld, _spec, _conv in parts:
        out.append(literal.replace("{", "{{").replace("}", "}}"))
        if fld is not None:
            order.setdefault(fld, len(order))
            out.append("{#%d}" % order[fld])
    return "".join(out), list(order)


def rename_fields(text: str, mapping: dict[str, str]) -> str:
    out = []
    for literal, fld, spec, conv in Formatter().parse(text):
        out.append(literal.replace("{", "{{").replace("}", "}}"))
        if fld is not None:
            out.append("{" + mapping.get(fld, fld) + (f"!{conv}" if conv else "") + (f":{spec}" if spec else "") + "}")
    return "".join(out)


def key_similarity(a: str, b: str) -> tuple[int, int, int]:
    sa, sb = a.split("."), b.split(".")
    suffix = 0
    while suffix < min(len(sa), len(sb)) and sa[-1 - suffix] == sb[-1 - suffix]:
        suffix += 1
    prefix = 0
    while prefix < min(len(sa), len(sb)) - suffix and sa[prefix] == sb[prefix]:
        prefix += 1
    return suffix + prefix, suffix, prefix


def params_ok(text: str, expected: frozenset[str]) -> bool:
    try:
        return R.parameter_names(text) == expected
    except R.PlaceholderError:
        return False


class Migration:
    def __init__(self, old_base, new_base, pack_messages: dict, *, ambiguous: str = "similar-key",
                 keep_stale: bool = False, param_rename: bool = True, copy: bool = True):
        self.old, self.new = old_base, new_base
        self.pack = pack_messages
        self.ambiguous_policy = ambiguous
        self.keep_stale = keep_stale
        self.param_rename = param_rename
        self.copy = copy
        self.out: dict[str, str] = {}
        self.events: dict[str, list] = defaultdict(list)
        self.used: set[str] = set()

    def run(self) -> dict[str, str]:
        old_text, new_text = self.old.messages, self.new.messages
        valid: dict[str, str] = {}
        for key, value in self.pack.items():
            if not isinstance(value, str):
                self.events["dropped"].append(dict(old_key=key, reason="value is not a string"))
            elif key in old_text and not params_ok(value, self.old.parameters[key]):
                self.events["dropped"].append(dict(old_key=key, reason="parameters do not match the old catalog",
                                                   old_zh=old_text[key], translation=value))
            else:
                valid[key] = value
        by_text: dict[str, list[tuple[str, str]]] = defaultdict(list)
        by_shape: dict[str, list[tuple[str, str, list[str]]]] = defaultdict(list)
        for key, value in valid.items():
            if key in old_text:
                by_text[old_text[key]].append((key, value))
                shaped = shape(old_text[key])
                if shaped and self.old.parameters[key]:
                    by_shape[shaped[0]].append((key, value, shaped[1]))

        for nk, ntext in new_text.items():
            nparams = self.new.parameters[nk]
            if nk in valid and old_text.get(nk) == ntext:
                self._assign(nk, valid[nk], "kept", [nk])
                continue
            if nk in valid and nk not in old_text and params_ok(valid[nk], nparams):
                self._assign(nk, valid[nk], "kept_unverified", [nk],
                             note="key not in the old catalog; kept because it exists in the new one")
                continue
            stale = nk in valid and nk in old_text          # same key, changed zh text
            assigned = False
            candidates = by_text.get(ntext)
            if candidates:
                assigned = self._from_candidates(nk, ntext, list(candidates), "rekeyed")
            elif self.param_rename and nparams:
                shaped = shape(ntext)
                matches = by_shape.get(shaped[0]) if shaped else None
                renamed = []
                for old_key, value, old_order in matches or []:
                    candidate = rename_fields(value, dict(zip(old_order, shaped[1])))
                    if params_ok(candidate, nparams):
                        renamed.append((old_key, candidate))
                if renamed:
                    assigned = self._from_candidates(nk, ntext, renamed, "params_renamed")
            if stale:
                record = dict(key=nk, old_zh=old_text[nk], new_zh=ntext, old_translation=valid[nk], kept=False)
                if assigned:
                    record["replaced_by"] = self.out[nk]
                elif self.keep_stale and params_ok(valid[nk], nparams):
                    record["kept"] = True
                    self._assign(nk, valid[nk], "stale_kept", [nk])
                self.events["stale"].append(record)
                self.used.add(nk)

        new_keys_by_text: dict[str, list[str]] = defaultdict(list)
        for key, text in new_text.items():
            new_keys_by_text[text].append(key)
        for key, value in valid.items():
            if key in self.used:
                continue
            if key in old_text:
                holders = new_keys_by_text.get(old_text[key], [])
                if holders and all(self.out.get(h) == value for h in holders):
                    continue                    # same text, same translation already present: nothing lost
                if holders:
                    reason = (f"key removed; its zh text now belongs to {', '.join(holders[:3])}, which kept a "
                              "different translation of its own")
                else:
                    reason = "key removed and its zh text no longer exists"
                self.events["dropped"].append(dict(old_key=key, reason=reason, old_zh=old_text[key], translation=value))
            elif key not in new_text:
                self.events["dropped"].append(dict(old_key=key, reason="key unknown in both catalogs", translation=value))
            else:
                self.events["dropped"].append(dict(old_key=key, reason="parameters do not match the new catalog",
                                                   new_zh=new_text[key], translation=value))
        self._suggest()
        return {k: self.out[k] for k in new_text if k in self.out}

    def _assign(self, nk, value, status, sources, note=""):
        self.out[nk] = value
        self.used.update(sources)
        if status != "kept":
            self.events[status].append(dict(new_key=nk, sources=sources, translation=value, **({"note": note} if note else {})))
        else:
            self.events["kept_count"].append(nk)

    def _from_candidates(self, nk, ntext, candidates, status) -> bool:
        """Assign from old (key, translation) candidates; returns True when a translation was assigned.

        A candidate whose old key is gone from the new catalog is a rename ("rekeyed"/"params_renamed");
        one whose key still exists is a copy to another key with the same zh text ("copied"/"copied_params").
        """
        new_text = self.new.messages
        self.used.update(k for k, _v in candidates if k not in new_text)
        if not self.copy:
            candidates = [(k, v) for k, v in candidates if k not in new_text]
            if not candidates:
                return False
        distinct = list(dict.fromkeys(v for _k, v in candidates))
        sources = [k for k, _v in candidates]
        if all(k in new_text for k in sources):
            status = "copied" if status == "rekeyed" else "copied_params"
        if len(distinct) == 1:
            self._assign(nk, distinct[0], status, sources)
            return True
        record = dict(new_key=nk, zh=ntext, candidates=[dict(old_key=k, translation=v) for k, v in candidates])
        self.events["ambiguous"].append(record)
        if self.ambiguous_policy == "similar-key":
            scored = sorted(((key_similarity(nk, k), k, v) for k, v in candidates), reverse=True)
            if scored[0][0] == scored[1][0] and scored[0][2] != scored[1][2]:
                record["resolution"] = "skipped (tie in key similarity)"
                return False
            record["resolution"] = f"took {scored[0][1]} (most similar key)"
            self.out[nk] = scored[0][2]
            return True
        record["resolution"] = "skipped (--ambiguous skip)"
        return False

    def _suggest(self):
        new_text = self.new.messages
        old_values = set(self.old.messages.values())
        orphans = [(k, t) for k, t in new_text.items() if k not in self.out and t not in old_values]
        for entry in self.events["dropped"]:
            if not entry.get("old_zh"):
                continue
            source = entry["old_zh"]
            best = []
            matcher = difflib.SequenceMatcher(autojunk=False)
            matcher.set_seq2(source)
            for key, text in orphans:
                matcher.set_seq1(text)
                if matcher.real_quick_ratio() < 0.6 or matcher.quick_ratio() < 0.6:
                    continue
                ratio = matcher.ratio()
                if ratio >= 0.6:
                    best.append((ratio, key, text))
            best.sort(reverse=True)
            entry["suggestions"] = [dict(new_key=k, ratio=round(r, 3), new_zh=t) for r, k, t in best[:2]]


def _configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass


def main(argv=None) -> int:
    _configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("old_base")
    parser.add_argument("new_base")
    parser.add_argument("old_pack")
    parser.add_argument("new_pack")
    parser.add_argument("--report", help="write the full migration report (JSON)")
    parser.add_argument("--ambiguous", choices=("similar-key", "skip"), default="similar-key")
    parser.add_argument("--keep-stale", action="store_true", help="keep translations whose zh text changed")
    parser.add_argument("--no-param-rename", action="store_true")
    parser.add_argument("--no-copy", action="store_true",
                        help="only move translations of keys that disappeared; never copy to new same-text keys")
    parser.add_argument("--max-print", type=int, default=20)
    parser.add_argument("--fail-on-loss", action="store_true")
    args = parser.parse_args(argv)

    out_path = Path(args.new_pack)
    if out_path.resolve() in {Path(p).resolve() for p in (args.old_base, args.new_base, args.old_pack)}:
        print("ERROR the output path must differ from every input", file=sys.stderr)
        return 2
    try:
        old_base, new_base = R.load_base(args.old_base), R.load_base(args.new_base)
    except R.BaseError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    old_check = R.validate_pack_file(args.old_pack, old_base)
    payload = old_check.payload
    if not isinstance(payload, dict) or not isinstance(payload.get("messages"), dict):
        print(f"ERROR old pack {args.old_pack} has no readable messages object", file=sys.stderr)
        return 2
    first = old_check.first_error("install")
    migration = Migration(old_base, new_base, payload["messages"], ambiguous=args.ambiguous,
                          keep_stale=args.keep_stale, param_rename=not args.no_param_rename, copy=not args.no_copy)
    messages = migration.run()
    header = {name: payload.get(name) for name in ("format_version", "catalog_id", "locale", "display_name")}
    new_payload = dict(header, messages=messages)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(R.serialize_pack(new_payload))
    check = R.validate_pack_file(out_path, new_base)
    locale = header.get("locale")
    mode = "both" if isinstance(locale, str) and out_path.name == f"{locale}.json" else "install"
    accepted = check.accepted(mode)

    ev = migration.events
    counts = Counter({k: len(v) for k, v in ev.items()})
    print(f"old base : {old_base.path} ({len(old_base.messages)} messages{', ' + old_base.known if old_base.known else ''})")
    print(f"new base : {new_base.path} ({len(new_base.messages)} messages{', ' + new_base.known if new_base.known else ''})")
    print(f"old pack : {args.old_pack} ({len(payload['messages'])} entries; against old base: "
          f"{'valid' if first is None else 'INVALID, first error ' + first.code})")
    print(f"new pack : {out_path} ({len(messages)} entries, {100.0 * len(messages) / max(1, len(new_base.messages)):.1f}% "
          f"of new base) -> upstream {mode}: {'ACCEPTED' if accepted else 'REJECTED'}")
    print("counts   : " + ", ".join(f"{k}={counts[k]}" for k in
                                     ("kept_count", "kept_unverified", "rekeyed", "params_renamed", "copied",
                                      "copied_params", "ambiguous", "stale", "stale_kept", "dropped") if counts[k]))
    added = [k for k in new_base.messages if k not in old_base.messages]
    print(f"catalog  : {len(added)} new keys, {sum(1 for k in old_base.messages if k not in new_base.messages)} removed keys, "
          f"{sum(1 for k in new_base.messages if k in old_base.messages and old_base.messages[k] != new_base.messages[k])} "
          f"changed texts; {sum(1 for k in new_base.messages if k not in messages)} new-base keys untranslated")
    limit = args.max_print
    for event in ev.get("rekeyed", [])[:limit]:
        print(f"REKEYED   {event['new_key']} <- {', '.join(event['sources'][:3])}")
    for event in ev.get("params_renamed", [])[:limit]:
        print(f"PARAMS    {event['new_key']} <- {', '.join(event['sources'][:3])}: {event['translation']!r}")
    for event in ev.get("copied", [])[:limit] + ev.get("copied_params", [])[:limit]:
        print(f"COPIED    {event['new_key']} <- {', '.join(event['sources'][:3])} (same zh text, source key still exists)")
    for event in ev.get("kept_unverified", [])[:limit]:
        print(f"KEPT?     {event['new_key']}: {event.get('note', '')}")
    for event in ev.get("ambiguous", [])[:limit]:
        options = "; ".join(f"{c['old_key']}={c['translation']!r}" for c in event["candidates"][:3])
        print(f"AMBIGUOUS {event['new_key']} zh={event['zh']!r}: {event['resolution']}; candidates {options}")
    for event in ev.get("stale", [])[:limit]:
        state = ("kept (--keep-stale)" if event.get("kept") else
                 "replaced by a text match" if "replaced_by" in event else "dropped (re-translate)")
        print(f"STALE     {event['key']} {state}: zh {event['old_zh']!r} -> {event['new_zh']!r}; "
              f"old translation {event['old_translation']!r}")
    for event in ev.get("dropped", [])[:limit]:
        hint = ""
        if event.get("suggestions"):
            s = event["suggestions"][0]
            hint = f"; closest new key {s['new_key']} ({s['ratio']}) zh={s['new_zh']!r}"
        print(f"DROPPED   {event['old_key']}: {event['reason']}{hint}")
    for category in ("rekeyed", "params_renamed", "copied", "copied_params", "ambiguous", "stale", "dropped"):
        if counts[category] > limit:
            print(f"... {counts[category] - limit} more {category} (see --report)")
    for v in check.violations:
        if mode == "both" or mode in v.paths:
            print(f"OUTPUT INVALID [{v.code}] {v.where}: {v.detail}")
    if args.report:
        report = dict(old_base=dict(path=old_base.path, sha256=old_base.sha256),
                      new_base=dict(path=new_base.path, sha256=new_base.sha256),
                      old_pack=args.old_pack, new_pack=str(out_path),
                      old_pack_first_error=first.code if first else None,
                      output_validation=check.as_dict(mode), counts=dict(counts),
                      **{k: v for k, v in ev.items() if k != "kept_count"})
        report["output_validation"].pop("stats", None)
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not accepted:
        return 1
    lost_stale = [e for e in ev.get("stale", []) if not e.get("kept") and "replaced_by" not in e]
    if args.fail_on_loss and (counts["dropped"] or lost_stale or
                              any("skipped" in e.get("resolution", "") for e in ev.get("ambiguous", []))):
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
