#!/usr/bin/env python3
"""Check a Lean repository against POLICY.md (the machine-checkable rules).

Usage:
    python3 check_lean_policy.py <repo-root> [--axioms-file OUT.lean] [--max-examples N]

Reads <repo-root>/.lean-policy (TOML: policy, kind, english, lean_root).
Exit status 1 if any error is found. Warnings do not change the exit status.
"""
from __future__ import annotations

import argparse
import re
import sys
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

POLICY_VERSIONS = {"0.7.6", "0.7.5", "0.7.4", "0.7.3", "0.7.2", "0.7.1", "0.7.0", "0.6.4", "0.6.3", "0.6.2", "0.6.1", "0.6.0", "0.5.1", "0.5.0", "0.1.0", "0.2.0", "0.2.1", "0.3.0", "0.3.1", "0.3.2", "0.4.0", "0.4.1", "0.4.2", "0.4.3", "0.4.4"}
MATHLIB_REV = "v4.36.0"          # POLICY 3, from policy 0.7.0 (2026-12-02)
MATHLIB_REV_OLD = "v4.35.0-rc3"  # repos still declaring policy < 0.7.0
KINDS = {"public", "paper", "research"}
MAX_LINE = 100

# short tokens that are ordinary words in Mathlib-style names, or statement-label prefixes (POLICY 5.1)
ALLOWED_PREFIXES = set(
    """abs add sub mul div neg inv pow exp log sin cos tan sum one two zero le lt ge gt eq ne max min sq of map
    nat int rat inf sup top bot fst snd mem set fin id and or not iff ite dif cast coe re im has is ae lim
    thm lem cor prop rem def sec step ex arg dot sqrt off all any
    eps eta mu nu xi pi rho tau phi chi psi lam""".split()
)
BAD_FILE = re.compile(r"^(Misc|NoteRoute|Part[A-Z0-9_]|Batch|Tmp|Temp|Scratch|Work|Draft)")
JAPANESE = re.compile(r"[\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff00-\uffef]")
DECL = re.compile(
    r"^(?P<mods>(?:@\[[^\]]*\]\s*)?(?:(?:private|protected|noncomputable|nonrec|partial|unsafe)\s+)*)"
    r"(?P<kw>theorem|lemma|def|abbrev|structure|instance|inductive|class)\s+(?P<name>[^\s:({\[]+)"
)
FORBIDDEN = [
    ("sorry", re.compile(r"\bsorry\b")),
    ("admit", re.compile(r"\badmit\b")),
    ("axiom", re.compile(r"^\s*(?:private\s+)?axiom\b", re.M)),
    ("native_decide", re.compile(r"\bnative_decide\b")),
]


def strip_comments(src: str) -> str:
    """Remove `--` line comments and nested `/- -/` block comments (docstrings included). Keeps newlines."""
    out, i, depth, n = [], 0, 0, len(src)
    while i < n:
        if depth == 0 and src.startswith("--", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/-", i):
            depth += 1
            i += 2
            continue
        if depth > 0 and src.startswith("-/", i):
            depth -= 1
            i += 2
            continue
        if depth > 0:
            if src[i] == "\n":
                out.append("\n")
            i += 1
            continue
        out.append(src[i])
        i += 1
    return "".join(out)


class Report:
    def __init__(self, max_examples: int):
        self.errors: dict[str, list[str]] = defaultdict(list)
        self.warnings: dict[str, list[str]] = defaultdict(list)
        self.max = max_examples

    def err(self, rule: str, msg: str):
        self.errors[rule].append(msg)

    def warn(self, rule: str, msg: str):
        self.warnings[rule].append(msg)

    def print(self):
        for title, d in (("ERROR", self.errors), ("WARNING", self.warnings)):
            for rule, msgs in sorted(d.items()):
                print(f"{title} [{rule}] {len(msgs)} 件")
                for m in msgs[: self.max]:
                    print(f"    {m}")
                if len(msgs) > self.max:
                    print(f"    … ほか {len(msgs) - self.max} 件")
        ne, nw = sum(map(len, self.errors.values())), sum(map(len, self.warnings.values()))
        print(f"\n合計: エラー {ne} 件, 警告 {nw} 件")
        return ne


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--axioms-file")
    ap.add_argument("--max-examples", type=int, default=5)
    ap.add_argument("--assume", metavar="TOML", help="試しの検査: .lean-policy の代わりに使う中身（例 'kind=\"public\"'）")
    a = ap.parse_args()
    root = Path(a.repo).resolve()
    rep = Report(a.max_examples)

    # --- .lean-policy (POLICY 9)
    pf = root / ".lean-policy"
    if a.assume is not None:
        conf = tomllib.loads(a.assume.replace(";", "\n"))
        conf.setdefault("policy", "0.1.0")
        print(f"（試しの検査: .lean-policy の代わりに {conf}）")
    elif not pf.exists():
        rep.err("9 宣言", f"{pf} が無い（kind=research, english=false, lean_root='.' とみなして続ける）")
        conf = {}
    else:
        conf = tomllib.loads(pf.read_text())
    kind = conf.get("kind", "research")
    english = bool(conf.get("english", False)) or kind in ("public", "paper")
    lean_root = root / conf.get("lean_root", ".")
    if kind == "paper":
        rep.warn("1 種類", 'kind = "paper" は v0.3.1 で廃止（論文の Lean は公開ライブラリの中に題目ごとに置く）. "public" にする')
    if pf.exists() or a.assume is not None:
        if conf.get("policy") not in POLICY_VERSIONS:
            rep.err("9 宣言", f"policy = {conf.get('policy')!r} は既知の版 {sorted(POLICY_VERSIONS)} でない")
        if kind not in KINDS:
            rep.err("9 宣言", f"kind = {kind!r} は {sorted(KINDS)} のどれでもない")
    strict = kind in ("public", "paper")

    # --- manuscripts (POLICY 2.5): papers are copyrighted works; no TeX/PDF of papers in any repository
    import subprocess
    try:
        tracked = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True, check=True).stdout.split()
    except Exception:
        tracked = [str(p.relative_to(root)) for p in root.rglob("*")
                   if p.is_file() and ".git" not in p.parts and ".lake" not in p.parts]
    for f in tracked:
        if re.search(r"\.(tex|pdf|bib|bbl|docx)$", f, re.I) and not f.startswith("notes/"):
            msg = f"{f}: 論文の原稿・PDF の候補（ノートの PDF なら notes/ に置く）"
            if strict:  # only repositories to be made public (POLICY 2.5)
                rep.err("2.5 論文", msg)

    # --- catalog (POLICY 7): public libraries keep the source ↔ declaration table in CATALOG.md
    if strict and not (root / "CATALOG.md").exists():
        rep.err("7 目録", "CATALOG.md（出典の番号 ↔ 宣言名の目録）が無い")

    # --- lakefile (POLICY 3, 4)
    lf = lean_root / "lakefile.toml"
    libs: list[str] = []
    if not lf.exists() and conf.get("libs"):
        libs = list(conf["libs"])
        rep.warn("4 lakefile", f"{lf} が無い。libs = {libs} を検査する（型検査のスクリプトで同じ leanOptions を -D で渡すこと）")
    elif not lf.exists():
        rep.err("4 lakefile", f"{lf} が無い（lakefile.lean は未対応）")
    else:
        lake = tomllib.loads(lf.read_text())
        def flat(d, pre=""):
            out = {}
            for k, v in d.items():
                if isinstance(v, dict):
                    out |= flat(v, f"{pre}{k}.")
                else:
                    out[f"{pre}{k}"] = v
            return out
        opts = flat(lake.get("leanOptions", {}))  # `weak.linter.x = true` is nested by tomllib
        need = {"relaxedAutoImplicit": False}
        if strict:
            need |= {"autoImplicit": False, "weak.linter.mathlibStandardSet": True}
        for k, v in need.items():
            if opts.get(k) != v:
                rep.err("4 lakefile", f"[leanOptions] {k} = {str(v).lower()} が無い")
        try:
            declared = tuple(int(x) for x in str(conf.get("policy", "0.1.0")).split("."))
        except ValueError:
            declared = (0, 1, 0)
        rev = MATHLIB_REV if declared >= (0, 7, 0) else MATHLIB_REV_OLD
        if rev != MATHLIB_REV:
            rep.warn("3 版", f"policy = {conf.get('policy')!r} は {MATHLIB_REV_OLD} の版. 規約は {MATHLIB_REV}（policy 0.7.0 以上）に上げる")
        for r in lake.get("require", []):
            if r.get("name") == "mathlib" and r.get("rev") != rev:
                rep.err("3 版", f"mathlib の rev = {r.get('rev')!r}（policy {conf.get('policy')} では {rev}）")
        tc = lean_root / "lean-toolchain"
        if tc.exists() and rev not in tc.read_text():
            rep.err("3 版", f"lean-toolchain = {tc.read_text().strip()}（policy {conf.get('policy')} では {rev}）")
        libs = [l["name"] for l in lake.get("lean_lib", [])]

    # --- collect files
    files: list[tuple[str, Path]] = []
    for lib in libs:
        rootfile = lean_root / f"{lib}.lean"
        if rootfile.exists():
            files.append((lib, rootfile))
        d = lean_root / lib
        if d.is_dir():
            files += [(lib, p) for p in sorted(d.rglob("*.lean")) if ".lake" not in p.parts]
    if not files:
        rep.err("4 lakefile", "lean_lib のファイルが見つからない")

    prefixes: Counter[str] = Counter()
    prefix_examples: dict[str, str] = {}
    defnames: set[str] = set()
    theorems: list[tuple[str, str]] = []  # (lib, full name)
    for lib, p in files:
        rel = p.relative_to(root)
        src = p.read_text()
        code = strip_comments(src)
        # forbidden (4.3)
        for tok, rx in FORBIDDEN:
            for m in rx.finditer(code):
                line = code.count("\n", 0, m.start()) + 1
                rep.err("4.3 禁止", f"{rel}:{line}: {tok}")
        # file name (5.4)
        stem = p.stem
        if p != lean_root / f"{lib}.lean":
            if BAD_FILE.match(stem) or (re.search(r"\d+$", stem) and not re.search(r"Step\d+$", stem)) or re.search(
                r"(^|[a-z])[VW]\d", stem
            ):
                rep.err("5.4 ファイル名", f"{rel}: 作業の回・通し番号のような名前")
        # module docstring right after imports (6.2)
        lines = src.splitlines()
        k = 0
        if lines and lines[0].strip() == "/-":  # Mathlib-style copyright header before the imports
            while k < len(lines) and lines[k].strip() != "-/":
                k += 1
            k += 1
        elif strict:
            rep.err("4.1 著作権", f"{rel}: 冒頭に著作権の表記 /- Copyright … -/ が無い")
        while k < len(lines) and (lines[k].strip() == "" or lines[k].startswith("import ") or lines[k].startswith("module")
                                  or lines[k].startswith("public import") or lines[k].startswith("--")):
            k += 1
        if k >= len(lines) or not lines[k].lstrip().startswith("/-!"):
            rep.err("6.2 冒頭", f"{rel}: import の直後にモジュールの説明文 /-! … -/ が無い")
        # language (4.1, 4.2)
        if english:
            ja = [i + 1 for i, l in enumerate(lines) if JAPANESE.search(l)]
            if ja:
                rep.err("4 英語", f"{rel}: 日本語の行 {len(ja)} 行（最初は {ja[0]} 行目）")
        # long lines (4.1, 4.2)
        long_ = [i + 1 for i, l in enumerate(lines) if len(l) > MAX_LINE and "http" not in l]
        if long_:
            (rep.err if strict else rep.warn)("4 行の長さ", f"{rel}: 100 字を超える行 {len(long_)} 行（最初は {long_[0]} 行目）")
        # namespaces and declarations (4.3, 5)
        stack: list[tuple[str, str]] = []
        for ln, line in enumerate(code.splitlines(), 1):
            s = line.strip()
            m = re.match(r"namespace\s+(\S+)", s)
            if m and not line.startswith(" "):
                name = m.group(1)
                if not any(t == "ns" for t, _ in stack) and not (name == lib or name.startswith(lib + ".")):
                    rep.err("4.3 名前空間", f"{rel}:{ln}: 最上位の名前空間 {name}（ライブラリ名 {lib} で始まらない）")
                stack.append(("ns", name))
                continue
            m = re.match(r"(?:noncomputable\s+)?section\b\s*(\S*)", s)
            if m and not line.startswith(" "):
                stack.append(("sec", m.group(1)))
                continue
            if re.match(r"end\b", s) and not line.startswith(" ") and stack:
                stack.pop()
                continue
            if line.startswith(" "):
                continue
            m = DECL.match(s)
            if not m:
                continue
            name, kw = m.group("name"), m.group("kw")
            if strict and "private" not in m.group("mods") and kw in ("theorem", "lemma", "def", "abbrev", "structure", "class"):
                prev = [l for l in src.splitlines()[:ln - 1] if l.strip()][-1:] or [""]
                if not (prev[0].rstrip().endswith("-/") or prev[0].lstrip().startswith("@[")):
                    rep.err("4.1 説明文", f"{rel}:{ln}: {name} に説明文（/-- … -/）が無い")
            last = name.split(".")[-1]
            if kw in ("def", "abbrev", "structure", "inductive", "class"):
                defnames.add(last)
            if kw in ("theorem", "lemma"):
                pm = re.match(r"([a-z]{1,3}\d*)_", last)
                if pm:
                    prefixes[pm.group(1)] += 1
                    prefix_examples.setdefault(pm.group(1), f"{rel}:{ln}: {last}")
                if "private" not in m.group("mods"):
                    ns = ".".join(n for t, n in stack if t == "ns" and n)
                    full = name[len("_root_."):] if name.startswith("_root_.") else (f"{ns}.{name}" if ns else name)
                    theorems.append((lib, full))
            if not any(t == "ns" for t, _ in stack) and not name.startswith(lib + ".") and p != lean_root / f"{lib}.lean":
                rep.warn("4.3 名前空間", f"{rel}:{ln}: {name} が名前空間の外")

    # batch-like prefixes (5.3)
    lowered_defs = {d[:1].lower() + d[1:] for d in defnames}
    for pre, c in prefixes.most_common():
        if pre in ALLOWED_PREFIXES or pre in lowered_defs:
            continue
        if len(pre) == 1:  # a variable name (`d_gt_dstar`)
            continue
        if re.search(r"\d", pre) and c >= 3:
            rep.err("5.3 接頭辞", f"'{pre}_' が {c} 個（通し番号の接頭辞）例 {prefix_examples[pre]}")
        elif c >= 5:
            rep.err("5.3 接頭辞", f"'{pre}_' が {c} 個（作業の回・担当の接頭辞なら禁止。題目の略記でも Mathlib の命名規則に直す）例 {prefix_examples[pre]}")

    if a.axioms_file:
        out = [f"import {lib}" for lib in libs] + [""] + [f"#print axioms {full}" for _, full in theorems]
        Path(a.axioms_file).write_text("\n".join(out) + "\n")
        print(f"{a.axioms_file}: #print axioms {len(theorems)} 個")

    print(f"{root}  kind={kind} english={english} ライブラリ={libs} ファイル {len(files)} 個, 定理 {len(theorems)} 個（private を除く）\n")
    return 1 if rep.print() else 0


if __name__ == "__main__":
    sys.exit(main())
