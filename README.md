# lean-policy

Conventions for the Lean repositories of the organization [analysis-lean](https://github.com/analysis-lean),
and a checker for the machine-checkable rules.

| file | content |
|:--|:--|
| `POLICY.md` | the policy (Japanese) |
| `skills/lean-policy/SKILL.md` | a short summary of the policy, also usable as a Claude Code skill |
| `scripts/check_lean_policy.py` | checker for the machine-checkable rules |

In short: public libraries contain only published results, cited and checked against the original source;
results that go beyond a source are included only with the author's approval and are marked
"extension (not in the source)"; no text of papers is copied; theorem names follow Mathlib's naming
convention; no `sorry`, `axiom` or `native_decide`; hypotheses taken from the literature are explicit.

## Use

Each repository declares the policy version it follows in a file `.lean-policy` (POLICY.md §9) and passes the checker:

```bash
python3 scripts/check_lean_policy.py /path/to/repo
python3 scripts/check_lean_policy.py /path/to/repo --axioms-file Axioms.lean   # list for #print axioms
```

As a Claude Code skill:

```bash
gh skill install analysis-lean/lean-policy lean-policy --agent claude-code --scope user
```

## 概要（日本語）

analysis-lean の Lean のレポに共通の規約（`POLICY.md`）と検査の道具。規約の版はこのレポのタグ。
規則の変更は管理者の判断を経て行い、未決の事項（`POLICY.md` 第 10 節）は決まるまで規則にしない。

## License

Apache License 2.0 (see `LICENSE`).
