# P-touch Cube API

Brother PT-P710BT ラベルプリンター用のシンプルなコマンドラインツール

## 必要なもの

- Brother PT-P710BT (USB接続)
- Python 3
- macOS

## セットアップ

```bash
# Python仮想環境の作成と依存関係のインストール
python3 -m venv /tmp/brother_pt_env
source /tmp/brother_pt_env/bin/activate
pip install pyusb pillow

# スクリプトを実行可能にする
chmod +x ptouch
```

## 使い方

### 基本的な使い方

```bash
./ptouch "Hello World"
./ptouch "こんにちは"
```

### PATH に追加して使う

`~/.zshrc` または `~/.bashrc` に以下を追加：

```bash
export PATH="$PATH:/Users/hashrock/code/cursor/p-touch-cube-api"
```

設定を反映：

```bash
source ~/.zshrc
```

どこからでも実行可能に：

```bash
ptouch "テストラベル"
```

## 機能

- 12mm テープ用に最適化
- 日本語・英語対応
- 太字フォント（ヒラギノ角ゴシック W6）
- 自動カット機能有効
- シンプルなコマンドラインインターフェース

## 技術的な詳細

このツールは Brother PT-CBP プロトコルを使用してラベルプリンターと直接USB通信を行います。

- プロトコル: PT-CBP (Raster Mode)
- 解像度: 180x180 dpi
- 通信方式: USB (pyusb)
- 画像処理: Pillow

## ライセンス

Apache License 2.0

## 参考

- [brother_pt](https://github.com/treideme/brother_pt) - PT-P710BT用のPythonパッケージ
- [Brother PT-9500PC Command Reference](https://archive.stecman.co.nz/files/datasheets/P-Touch-Cube/Brother-PT-9500PC-CBP-Raster-Mode-Command-Reference.pdf)
