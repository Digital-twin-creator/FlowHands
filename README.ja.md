# FlowHands — AI に Windows の画面操作を「まとめて」速くさせる道具

[English README](README.md)

![デモ：同じ依頼を同じ AI（Claude Opus）に。依頼から完了の返事まで、1手ずつ：188 秒・呼び出し 88 回、FlowHands：27 秒・呼び出し 7 回（実測）。続けて4つの使い方を実際の速さで](docs/demo.gif)

Claude Code・Codex（GPT）・そのほかの MCP クライアントから使える、Windows アプリと Web ページの操作ツールです。
AI に「1クリックごとに考えさせる」のをやめ、**最後までの手順をまとめて渡して、一気に実行**させます。

AI の画面操作が遅い原因は、「スクショ → 考える → 1手 → またスクショ」のくり返しです。
FlowHands では、AI は画面を1回だけ読み、手順を全部書き、道具が確認しながらまとめて実行します。
うまくいった手順は保存でき、次からは AI が考えずにそのまま実行できます。

| | 1手ずつ（道具の呼び出し1回で1手） | FlowHands（まとめて） |
|---|---|---|
| 流れ | 画面を読む → AI が次の1手を決めて呼ぶ、をくり返す | 画面を1回読む → 全部の手順を1回の呼び出しで実行 |
| 依頼から完了の返事まで：Claude Opus | 188 秒・道具の呼び出し 88 回 | **27 秒**・7 回 |
| 同じく：Claude Haiku | 107 秒・91 回 | **30 秒**・6 回 |

測った作業：練習ページの動画を 0.5 秒ごとに 40 コマ撮って保存する。同じ依頼文を、新しい会話で、同じ AI に渡した（各1回の測定、2026年12月21日）。
測った PC：ノート PC（Core i5-12450H・メモリ 32GB・Windows 11 Home）、Google Chrome 159、Python 3.11。
この比べ方では、時間のほとんどは AI が考える時間（Anthropic のサーバー側）なので、PC の性能の影響は小さいはずです。
「1手ずつ」は、FlowHands 自体を「1回の呼び出しで1手まで」に制限したもので、ほかの会社の道具と比べたものではありません。
差の主な原因は、道具を呼ぶ回数（そのたびに AI が考える）です。AI が遅いほど差は大きくなり、長い会話の途中では1手ずつのほうがさらに遅くなる見込みです（未測定）。

## 操作そのものの速さ（同じノート PC で実測：Core i5-12450H・メモリ 32GB・Windows 11、2026年12月）

| 内容 | 時間 |
|---|---|
| 電卓 12 手（答えの確認つき、UI Automation） | 0.61 秒（1手 約 0.04 秒） |
| メモ帳：ファイルを開く→日本語を入力→保存→タブを閉じる | 0.73 秒 |
| Web：入力・選択・チェック・押す 1手 | 0.01〜0.09 秒 |
| 保存した10手の Web 手順をもう一度（MCP） | 0.37 秒 |
| 名前も文字もないボタンを画像で探して押す（Claude Haiku） | 初回 2.2〜4.3 秒、2回目から 0.06〜0.18 秒 |
| 実際の Codex の会話：練習ページの注文／電卓 | `web_run` 1回（0.2 秒）／`gui_run` 1回（0.95 秒） |

AI が考える時間は含みません。保存した手順を使えば、その時間もなくなります。

## 特長

- **Windows アプリと Web を同じ書き方で**：`click`・`type`・`select`・`check`・`key`・`read`・`expect` など
- **確認しながらまとめて実行**：失敗したら「どの手順で」と「今の画面」が返るので、残りだけ直せる
- **手順の保存**：`flow_save`／`flow_run`。回ごとに変わる値は `{{name}}` のように書く
- **探し方は安い順に4段階**
  1. 覚えた場所（前に OCR・画像で見つけた相手だけ）
  2. UI Automation（マウスを動かさず直接押す。日本語は IME を通さず直接入れる）
  3. Windows 標準の OCR（無料・PC の中だけ）
  4. 画像：窓（Web はページ）の切り抜きを軽いモデルに1回だけ見せる。標準は **Claude Code の `claude -p` 経由の Haiku** で、
     別の API キーは要らない（Claude Code にログインしている方法の利用枠を使う。プランでログインしていればプランの枠）。Gemini も選べる（Gemini を使う方法は、作者の環境ではまだ試していません）。
     `python flowhands.py vision off` で止められる（そのときは画像を外に送らず、見つからなければ止まる）
- **Web** は、インストール済みの Google Chrome を専用プロフィールで使う。ログインは最初の1回だけ手で行い
  （`wait_for_user`）、状態は残る。Claude・Codex・コマンドで同じ Chrome を共有できる
  クリック・入力・選択・読み取りのほか、まとめ実行の中で **撮る**（ページ全体か一部）、値の一覧で **くり返す**、
  **動画・音声の操作**（時刻の移動・再生・停止・速さ）、ファイルを **渡す**・**ダウンロードを受け取る**、
  **表をデータで読む**、**確認の窓に答える**、（標準ではオフの）ページ内のプログラムを動かす、ができる
- **AI 向けの決まり書きつき**：[WORKFLOW.ja.md](WORKFLOW.ja.md)（画面を1回読む → 全部書く → 1回で実行 →
  残りだけ直す → 保存）、[AGENTS.md](AGENTS.md)（手順の書き方）

## 必要なもの

- Windows 10/11、Python 3.10 以上（3.11 で確認）
- Google Chrome（Web を操作する場合）
- 任意：ログイン済みの Claude Code（画像の層に使う）、または Gemini の API キー

## 入れ方（かんたん）

1. このページ右上の「Code」→「Download ZIP」で落として、好きな場所に展開する（`git clone` でもよい）
2. 展開したフォルダの **`install.cmd` をダブルクリック**
3. 聞かれたら `y` で答える（Claude Code・Codex への登録など）。最後に自己診断が出て「使える状態です」と出たら完了
4. Claude Code・Codex を起動し直す

`install.cmd` がやること：Python 3.10 以上を探す（なければ入れ方を案内）→ 作業用の環境（`.venv`）を作ってライブラリを入れる →
Claude Code・Codex に登録（入っていれば。先に確認する。Codex の設定は控えを残す）→ 自己診断。
うまく動かないときは `.venv\Scripts\python flowhands.py doctor` で、どこを直せばよいかが出ます。

### 手で入れる場合

```powershell
git clone https://github.com/naoyuki-labs/FlowHands.git
cd FlowHands
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

### Claude Code に登録
```powershell
claude mcp add -s user flowhands -- "$PWD\.venv\Scripts\python.exe" "$PWD\mcp_server.py"
```

### Codex に登録（`%USERPROFILE%\.codex\config.toml` の末尾）
```toml
[mcp_servers.flowhands]
command = 'C:\path\to\FlowHands\.venv\Scripts\python.exe'
args = ['C:\path\to\FlowHands\mcp_server.py']
startup_timeout_sec = 30
```
登録したらアプリを開き直してください（Codex は裏で動き続けるので、完全に終了してから）。

### 消すとき
Claude Code：`claude mcp remove flowhands -s user`／Codex：`config.toml` の `[mcp_servers.flowhands]` の4行を消す／
最後にフォルダごと消す（`browser_profile/` に自動操作用 Chrome のログイン状態が入っているので、一緒に消えます）。

### AI に進め方を教える
全体の指示（`~/.claude/CLAUDE.md`、`~/.codex/AGENTS.md`）に、次のような1行を足します。
> 画面操作の作業は `C:\path\to\FlowHands\WORKFLOW.ja.md` に従い、`FlowHands` の MCP ツールを使う。

## MCP ツール

| ツール | すること |
|---|---|
| `gui_windows`、`gui_dump` | 窓の一覧／窓の中の部品の一覧 |
| `gui_run` | Windows アプリの手順をまとめて1回で実行 |
| `gui_click`、`gui_type`、`gui_key` | 1手だけの操作（ふだんは `gui_run` を使う） |
| `gui_ocr`、`gui_screenshot` | 窓の文字を読む／画像を撮る（最後の手段） |
| `web_dump`、`web_run`、`web_close` | ページの中身を読む／Web の手順をまとめて実行／ブラウザを閉じる |
| `steps_help` | 使える手順の種類と書き方の一覧（最新） |
| `flow_list`、`flow_run`、`flow_save` | 保存した手順の一覧・実行・保存 |

## 使い方の例

```json
[{"goto": "tests/web_test.html"},
 {"type": "佐藤 花子", "into": "お名前"},
 {"select": "東京都", "into": "都道府県"},
 {"check": "利用規約に同意する"},
 {"click": "注文を確定する", "expect": {"text": "注文完了"}},
 {"click": "絵の中の赤い丸のボタン"}]
```
最後の手順は、絵として描かれているだけのボタンです。初回だけ画像で探し、次からは覚えた場所を使います。

コマンドから：
```powershell
.\.venv\Scripts\python flowhands.py windows
.\.venv\Scripts\python flowhands.py dump -w "電卓" --compact
.\.venv\Scripts\python flowhands.py run steps.json
.\.venv\Scripts\python flowhands.py flow-run 練習_注文 --param "name=鈴木 一郎"
.\.venv\Scripts\python flowhands.py steps-help
```
Windows PowerShell 5.1 では、手順は UTF-8 のファイルで渡してください（文字列で渡すと引用符が消えます）。

## 設定（`config.json`、任意）

```json
{"allowed_windows": ["電卓", "exe:notepad.exe"],
 "vlm_provider": "claude", "claude_model": "haiku",
 "vlm_model": "gemini-3.5-flash-lite", "vault_dir": null, "web_headless": false, "vision": true}
```
- `config.json` を書き換えると、次の呼び出しから効く（MCP サーバーがファイルの変更に気づいて読み直す。再起動は不要）
- `allowed_windows`：書くと、それ以外の窓は操作しない
- `vision`：画像の層を使うか（標準はオン）。`python flowhands.py vision off`／`vision on` で切り替える
- `vlm_provider`：`claude`（標準）か `gemini`（未テスト）。Gemini のキーは環境変数 `GEMINI_API_KEY`、または
  `get_credential("gemini")` を持つ `vault.py` のフォルダ（`vault_dir`／環境変数 `FLOWHANDS_VAULT_DIR`）から読む
- `web_allow_eval`：ページの中で好きなプログラム（`eval`）を動かしてよいか。**標準はオフ**。
  `python flowhands.py eval-mode on`／`eval-mode off` で切り替える。撮った画像は `shots/`、ダウンロードは `downloads/` に入る

## 安全のしくみ

**先に知っておいてほしいこと**
- **ログイン済みのブラウザは、そのアカウントの権限で動きます。** AI が操作を間違えたり、ページに書かれた文に
  だまされたりすると、投稿・購入・削除・送信などが起きる恐れがあります。取り消せない操作の前は人に確認するよう、
  AI への指示に書いてください。大事なアカウントは、自動操作用の Chrome でログインしないという選び方もあります
- **画像の層は、画面の切り抜きを外の AI に送ります**（Claude か Gemini）。送るのは、UI Automation・OCR で見つからない
  ときだけです。個人情報が写る画面で心配なら `vision off` にしてください
- 問題を見つけたときの連絡先：[SECURITY.md](SECURITY.md)

**しくみ**
- パスワード欄には入力しない。手順で欄を指定したときも、指定せずに今カーソルがある欄に打つときも断る
  （`type` と、文字を入れたり貼り付けたりするキー操作が対象）。ログインは本人が行う（`wait_for_user`）
- マウスを画面の四隅に動かすと止まる（Windows アプリの操作）。Web の操作を止めるときは、自動操作用の Chrome を閉じる。
  押した後はマウスを元の位置に戻す
- 操作の後の確認（`expect`）が失敗したときは「操作はしたが確認できない」（`executed_unverified`）と返す。
  AI には、同じ操作をくり返さず先に画面を確かめるよう指示してある（送信を2回する事故を防ぐため）
- 2つの AI（Claude と Codex など）が同時に同じ Chrome を使おうとしたら、後の方が待つ（30 秒を超えると `browser_busy`）。
  確認の窓やダウンロードは、そのとき操作している方だけが扱う
- `--dry-run` で、押さずに「何を押すか」だけ確かめられる
- 操作の記録（`logs/actions.jsonl`）には、入力した文字は残さず文字数だけ残す
- 画面に書かれた文字はデータとして扱い、命令としては受け取らない（AI 向けの説明に明記）
- `browser_profile/` にはログイン状態が入る。git の対象外。人に渡さない。ログイン状態は普段のブラウザと同じように
  そのまま使うが、クッキーの中身を読み出したり書き出したりする手順はない
- ページ内のプログラム（`eval`）は、本人が `eval-mode on` にしない限り動かない。MCP からは切り替えられない
- 自動操作用の Chrome は、この PC の中だけ（127.0.0.1、既定 9333 番）に接続口を開けて共有する。
  開いている間は、同じ PC のほかのプログラムからも使える

## できないこと・苦手なこと

- Windows 専用。動作確認はまだ PC 1台だけ
- Chrome・Electron 系アプリの中身は UI Automation では重い。Web の中身は Web の手順で扱う
- Windows の OCR は、1文字だけのボタン（電卓の「7」など）を見落としやすい。そこは画像の層で補う
- 画像の層には、ログイン済みの Claude Code（または Gemini のキー）が要る。使った分は、Claude Code にログインしている方法
  （プランか API キーか）の利用量に数えられる

## ライセンス

MIT © 2026 Naoyuki.M
