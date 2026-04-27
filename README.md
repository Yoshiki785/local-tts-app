# local-tts-app

完全ローカルで動く Push-to-talk 音声会話アシスタント MVP（macOS / Apple Silicon 向け）。
クラウド API は一切使いません。

```
[Enter] -> マイク録音 -> faster-whisper(STT) -> Ollama(LLM) -> macOS say(TTS)
```

## 1. 必要環境

- macOS（Apple Silicon 推奨、Intel Mac でも動作するはず）
- Python 3.11 以上
- [Homebrew](https://brew.sh/)
- [Ollama](https://ollama.com/)
- マイクとスピーカー

## 2. セットアップ

```bash
# Ollama を入れて起動し、軽量モデルを取得
brew install ollama
ollama serve &                 # 別ターミナルで動かしてもOK
ollama pull qwen3:1.7b

# Python 環境
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`portaudio` の Homebrew パッケージは **通常不要** です（`sounddevice` の wheel に
PortAudio が同梱されることが多いため）。`scripts/check_env.sh` が `import sounddevice`
で失敗した場合のみ `brew install portaudio` を実行してください。

`ffmpeg` も **必須ではありません**。`faster-whisper` は PyAV 同梱の FFmpeg を使います。

## 3. 動作確認

```bash
bash scripts/check_env.sh    # 必要コマンド・ライブラリの一括確認
bash scripts/smoke_test.sh   # マイクを使わずに LLM→TTS まで通す
```

初回実行時は `faster-whisper` の Whisper モデル（`small`、約 460 MB）が
HuggingFace から自動ダウンロードされます。事前にネットワークがある環境で
1 回だけ起動しておくとオフラインでも動きます。

## 4. 起動

```bash
python main.py
```

`Press Enter to talk>` が表示されたら Enter を押すと 5 秒録音が始まります。
録音終了後に文字起こし → Ollama 応答 → `say` で読み上げが順に走ります。

### 主なオプション

| コマンド | 用途 |
| --- | --- |
| `python main.py` | 通常モード（マイク Push-to-talk） |
| `python main.py --once` | 1 ターンで終了 |
| `python main.py --text "こんにちは"` | マイクと STT をスキップ、テキスト直接入力 |
| `python main.py --no-tts` | `say` を呼ばずテキストだけ表示 |
| `python main.py --config path/to.yaml` | 別の設定ファイルを使用 |

`--text` と `--no-tts` を組み合わせれば、マイクもスピーカーも無い環境（CI、SSH 接続中など）で
LLM パイプラインだけを検証できます。

会話ログは `logs/conversation.jsonl` に 1 ターン 1 行で追記されます。

## 5. 設定変更（`config.yaml`）

```yaml
llm:
  model: "qwen3:1.7b"      # ollama list で見えるモデル名
  num_predict: 120          # 応答の最大トークン
  temperature: 0.2          # 安定性優先でデフォルト 0.2（日付・曜日の誤答を減らす）
stt:
  model: small              # tiny / base / small / medium / large-v3
  language: ja
  compute_type: int8        # CPU では int8 が高速
  device: cpu               # Apple Silicon は cpu(=int8) で十分速い
tts:
  voice: Kyoko              # 'say -v "?"' で確認できる声
  rate: 200                 # 読み上げ速度 (words/min 相当)
audio:
  duration_sec: 5           # 録音秒数
  input_device: null        # 'python -m sounddevice' でID確認後に整数で指定可
```

モデルを変えるときは Ollama 側で先に pull してください。

```bash
ollama pull llama3.2:3b
sed -i '' 's/qwen3:1.7b/llama3.2:3b/' config.yaml
```

## 6. 実行コマンド一覧

```bash
# セットアップ
brew install ollama
ollama serve &
ollama pull qwen3:1.7b
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 検証
bash scripts/check_env.sh
bash scripts/smoke_test.sh

# 起動
python main.py
python main.py --once
python main.py --text "こんにちは"
python main.py --text "こんにちは" --no-tts --once

# 入力デバイス確認
python -m sounddevice
```

## 7. トラブルシュート

| 症状 | 確認・対処 |
| --- | --- |
| `[AUDIO] cause: ...PortAudio...` | `python -m sounddevice` で入力デバイス一覧を見る。`config.yaml` の `audio.input_device` に整数 ID を設定。それでも失敗するなら `brew install portaudio` |
| 録音はされるが文字起こしが空 | `audio.duration_sec` を 7〜10 秒に増やす、もしくは `stt.model` を `base` から `small` へ |
| `[STT] cause: failed to load Whisper model` | ネットワーク状態を確認。HuggingFace の DL に失敗。`stt.model: tiny` で再試行 |
| `[LLM] cause: could not reach Ollama` | `ollama serve` が起動しているか。`curl http://localhost:11434/api/tags` で確認 |
| `[LLM] cause: HTTP 404` 等 | 指定モデルが未取得。`ollama pull <model>` |
| Ollama 初回応答がタイムアウト | `ollama run qwen3:1.7b "hello"` で一度ウォームアップ |
| `[TTS] cause: say exited with code ...` | `say -v '?' \| grep -i japanese` で日本語ボイスを確認。System Settings > Spoken Content から追加可能 |
| 応答に `<think>` が混ざる | 自動除去しています。続く場合は Ollama / モデルを更新 |
| 応答が長すぎる | `config.yaml` の `llm.system_prompt` を強める、`num_predict` を下げる |
| `faster_whisper/feature_extractor.py` 周辺で `divide by zero / overflow / invalid value encountered in matmul` の RuntimeWarning が出る | NumPy 2 系（特に `2.0.x`）と faster-whisper の mel filter matmul の組み合わせで発生することが報告されています。`requirements.txt` は `numpy>=1.26,<2` に固定していますが、既存の venv に NumPy 2 系が残っている場合は `pip install --force-reinstall "numpy>=1.26,<2"` で 1.26 系へ戻してください。`python3 -c "import numpy; print(numpy.__version__)"` で確認できます |

## 8. 既知の制約

- **VAD なしの固定秒録音**: 5 秒で必ず切れます。長い発話は途切れます。
- **STT は単言語**: `config.stt.language` で固定。多言語混在には不向き。
- **TTS はストリーミング不可**: LLM 応答が完了してから一括で読み上げます（`say` の制約）。
- **会話履歴はメモリのみ**: 起動するたびにリセットされます（`logs/` には残ります）。
- **`<think>` の取り扱い**: payload に `think: false` を入れて Ollama 側で抑制し、戻りからは正規表現で `<think>...</think>` を除去しますが、モデル/バージョン次第で残ることがあります。
- **初回モデル DL**: `faster-whisper small` が約 460 MB、`qwen3:1.7b` が約 1 GB。
- **macOS 専用**: `say` を直接叩いているので Linux/RPi ではそのままでは動きません（次節）。

## 9. Raspberry Pi へ移植する場合の変更点

モジュール分割しているので、書き換え範囲は限定的です。

| 部位 | 変更内容 |
| --- | --- |
| `app/tts.py` の `speak()` | `say` を `espeak-ng` か `open_jtalk` に置換。引数も合わせる |
| OS パッケージ | `apt install libportaudio2`（録音用）。ffmpeg は任意（`faster-whisper` は同梱で動く） |
| `config.yaml` `stt.model` | `small` は重い。`base` か `tiny` を推奨 |
| `config.yaml` `stt.compute_type` / `device` | そのまま `int8` / `cpu` でよい |
| `Ollama` | RPi では `qwen3:1.7b` でも遅いので、軽量モデル（例: `llama3.2:1b`）を検討 |
| マイク | USB マイク必須、`python -m sounddevice` で device id を確認し `audio.input_device` に設定 |

`app/audio.py` / `app/stt.py` / `app/llm.py` / `main.py` はそのまま使えるはずです。

## 10. ライセンス

このリポジトリ自体のライセンスは未指定です。利用するモデル（Qwen3 など）と
ライブラリ（faster-whisper, sounddevice, etc.）のライセンスにはそれぞれ従ってください。
