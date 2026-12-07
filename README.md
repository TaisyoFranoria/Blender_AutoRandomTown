# Blender_AutoRandomTown

部品を組み合わせて街などの背景を自動生成する Blender スクリプト。
2019 年に Blender 2.7x 向けに作った版（`legacy/`）を、今の Blender（4.4 / 5.0）向けに作り直している。
今の主な用途は、弾幕シューティング（Franoria2DShootingMobileProject）の**縦スクロール背景**。

## 使い方

画面を開かずに、コマンド 1 行で「地図を作る → 部品を並べる → 真上から撮る」まで行う。

```bash
blender -b --factory-startup -P generator/generate.py -- --seed 42 --out out
blender -b --factory-startup -P generator/generate.py -- --scene forest --seed 3 --out out
```

場面（`--scene`）:

| 名前 | 内容 |
|---|---|
| `town` | 住宅街（既定）。家・店・塔・木・空き地・公園 |
| `forest` | 森と川。うねる川と砂の岸、林と開けた草地、針葉樹と広葉樹、岩と茂み |
| `factory` | 工場地帯。のこぎり屋根の工場・倉庫・タンク群・紅白の煙突・コンテナ置き場・配管の資材置き場、縦に走る複線の線路 |
| `ruins` | 廃墟の街。住宅街と同じ地図で、屋根の落ちた家・倒れた塔・爆発の跡・道まで広がる草木 |

| 指定 | 内容 | 既定 |
|---|---|---|
| `--scene S` | 場面（上の表） | town |
| `--seed N` | 乱数の種。同じ種なら同じ街になる | 1 |
| `--width M` / `--length M` | 街の幅・長さのめやす（m）。道と区画の並びで少し伸びる | 72 / 288 |
| `--ppm N` | 1m を何ピクセルで撮るか | 15 |
| `--engine` | `eevee`（本番）/ `workbench`（素早い確認）/ `cycles` | eevee |
| `--samples N` | Eevee・Cycles のサンプル数 | 32 |
| `--out DIR` / `--name NAME` | 出力先・ファイル名の頭 | out / <scene>_<seed> |
| `--save-blend` | 確認用に .blend も保存 | — |

出力（`out/`、git 管理外）:

- `<name>.png` … 背景画像。**上端と下端がつながる**ので、縦にくり返して流せる
- `<name>.map.json` … 設計図（住宅街なら、どのマスが道・家・塔・公園か。`preview` に 1 行 1 文字の簡易表示つき。ほかの場面は木・区画・施設などの位置）
- `<name>.meta.json` … 画像の大きさ、街の大きさ（m）、種、Blender の版

地図だけなら Blender なしで確かめられる: `python generator/townmap.py 42`

## 作り

- `generator/townmap.py` … 地図（2 次元配列）を作る。Blender に依存しない
  - 区画のマスは 6m（古い版の並べる間隔）、道は 3m。区画は 2〜4 マス
  - マスの中身: 家（1/3 が 2 階建て、切妻・寄棟・平屋根）・店（平らな屋上、2〜3 階）・塔・木・空き地。区画ごと公園になることもある
  - 縦の並びは「道の行で始まり、区画で終わる」ので、上下につなげても並びが崩れない
- `generator/parts.py` … 仮の部品をプログラムで作り、地図どおりに 1 つのメッシュにまとめる（マテリアルは色ごとに 1 つ）。箱・円柱・球はひな形を一度だけ作って写すので速い（どの場面も 2 秒前後）
- `generator/scenes/` … 場面ごとの作り方。`generate()`（設計図を作る、Blender 不要）と `build()`（メッシュにする）を持つ。新しい場面はモジュールを足して `scenes/__init__.py` に 1 行登録する
  - `common.py` … 縦にループするノイズ（茂り具合など）・うねる線（川）・ばらした点（木の位置）など、場面に共通の道具
- `generator/generate.py` … 入口。街を上下にもう 1 つずつ並べて（コレクションのインスタンス）真ん中を正投影カメラで真上から撮る。端の家の影までそろうので、画像の上下がぴったりつながる

## 古い版（`legacy/`）

2019 年の版をそのまま残している（文字コードだけ Shift_JIS → UTF-8 に直した。`makehouse.py` の一部は当時から文字化けしている）。
土台・本体・屋根・部品の FBX をランダムに組み合わせて家を 100 個作り、10×10 に並べる仕組み。部品の FBX はリポジトリに入っていない。

| ファイル | 内容 |
|---|---|
| `TBA_genesis.py` | アドオン版（ボタン 2 つ：モデルデータ生成・並べる） |
| `makehouse.py`・`cycle_tais.py`・`cycle2_tais.py` | 家を 100 個作って FBX に書き出す |
| `summaryhouse.py`・`bund100_tais.py` | 100 個を 10×10 に並べる |
| `csv_tais.py` | CSV の地図で空き地を決めて並べる |
| `random_land.py` | 立方体をランダムに積む試し（書きかけ） |
| `memo.txt` | 「グラフィックとプログラマの橋渡しは XY の 2 次元配列」という考えのメモ |

## 今後

1. 部品ライブラリ（.blend）と「つなぎ目」で組み立てる。古い部品の FBX が見つかれば取り込む
2. 地図づくりの改善（大通りと路地・川や広場などの見どころ）、シューティングに組み込んでスマホで確認
3. テーマ別の部品セット、深度・影だけの画像、glTF 出力（必要になったら）

設計の記録: workspace の `works/2026-12-07_blender-auto-random-town-plan.md`
