# Security / セキュリティ

## Reporting / 連絡先
Please report security problems privately via GitHub's **"Report a vulnerability"** button on the
Security tab of this repository (private vulnerability reporting), not in a public issue.

セキュリティの問題は、公開の Issue ではなく、このリポジトリの Security タブにある
**「Report a vulnerability」**（非公開の報告）からお知らせください。

## What FlowHands can do on your PC / この道具ができること
- It clicks and types in Windows apps and in a Chrome window, with **your** logins in that Chrome.
- The vision layer sends **crops of the screen** to Claude (through `claude -p`) or Gemini, only when other
  ways to find an element fail. Turn it off: `python flowhands.py vision off`.
- The automation Chrome opens a DevTools port on **127.0.0.1 only** (default 9333). Any program on the same PC
  can use it while that Chrome is open.
- Page JavaScript (`eval`) is off unless you run `python flowhands.py eval-mode on`.

- Windows アプリと Chrome を、**あなたの**ログイン状態のまま操作します
- 画像の層は、ほかの方法で見つからないときだけ、**画面の切り抜き**を Claude（`claude -p` 経由）か Gemini に送ります。
  止めるには `python flowhands.py vision off`
- 自動操作用 Chrome は **127.0.0.1 だけ**に接続口（既定 9333 番）を開けます。開いている間は、同じ PC のほかの
  プログラムからも使えます
- ページ内のプログラム（`eval`）は、`python flowhands.py eval-mode on` にしない限り動きません

## Never share / 人に渡さないもの
`browser_profile/` (web logins), `config.json`, `logs/`, `cache/`. They are git-ignored.
