# lean-policy

組織 [analysis-lean](https://github.com/analysis-lean) の Lean のレポに共通の規約と、その検査の道具です。
（English version below.）

| ファイル | 中身 |
|:--|:--|
| [`POLICY.md`](POLICY.md) | **規約の本文（日本語）**。Lean を書く前・プルリクエストを出す前に読んでください |
| [`COPYRIGHT.md`](COPYRIGHT.md) | 著作権の整理。論文の結果を Lean にしてよい根拠と、写してはいけないもの |
| [`skills/lean-policy/SKILL.md`](skills/lean-policy/SKILL.md) | 規約の要約。Claude Code のスキルとしても使えます |
| [`scripts/check_lean_policy.py`](scripts/check_lean_policy.py) | 機械で確かめられる規則の検査スクリプト |

## 要点

- **載せるもの**: 発表済み（論文・教科書）の結果だけ。出典は原典と照合して書きます。外部の公開ライブラリ（Mathlib など）にあるものは証明し直さずに引用します。
- **拡張**: 出典を一般化・訂正したものは、著者の承認を得たうえで「extension (not in the source)」と明記して載せます。
- **論文の結果と本文**: 論文で得られた事実・命題・証明の筋道・式は著作権の対象外なので、許諾なしに Lean にできます。論文の文章・図・表・PDF は著作物なので、公開のレポに置かず、説明文にも長く写さず、定理番号で引きます。教科書を本の順に網羅して公開するときは許諾を得ます。根拠は [`COPYRIGHT.md`](COPYRIGHT.md)。
- **メンバーの未発表の結果**: 著者（共著なら全員）の許諾なしには載せません。
- **書式**: Mathlib のスタイルガイドに従います（英語の説明文、結論を述べる名前、1 行 100 字以内、標準のリンタで警告 0）。
- **禁止**: `sorry`、`admit`、`axiom`、`native_decide`。文献から引く事実は定理の仮定として明示します。
- **変更の流れ**: main は保護されています。変更はプルリクエストで出し、承認を経て入れます。

## 使い方

各レポは、従う規約の版をファイル `.lean-policy` に書き（POLICY.md 第 9 節）、検査を通します。

```bash
python3 scripts/check_lean_policy.py /path/to/repo
python3 scripts/check_lean_policy.py /path/to/repo --axioms-file Axioms.lean   # #print axioms の一覧を作る
```

Claude Code のスキルとして入れる場合:

```bash
gh skill install analysis-lean/lean-policy lean-policy --agent claude-code --scope user
```

規約の版はこのレポのタグです。規則の変更は管理者の判断を経て行い、未決の事項（POLICY.md 第 10 節）は決まるまで規則にしません。

---

## English

Conventions for the Lean repositories of the organization [analysis-lean](https://github.com/analysis-lean),
and a checker for the machine-checkable rules. The policy itself (`POLICY.md`) is written in Japanese;
an English translation will be added when needed.

In short: public libraries contain only published results, cited and checked against the original source;
results that go beyond a source are included only with the author's approval and are marked
"extension (not in the source)"; results, statements and proofs of papers are not copyrightable and may be
formalized without permission, but no text, figures or tables of papers are copied (see `COPYRIGHT.md`, in Japanese); theorem names follow Mathlib's naming
convention; no `sorry`, `axiom` or `native_decide`; hypotheses taken from the literature are explicit.
Each repository declares the policy version it follows in `.lean-policy` and passes
`scripts/check_lean_policy.py`. Changes go through pull requests; main is protected.

## License

Apache License 2.0 (see `LICENSE`).
