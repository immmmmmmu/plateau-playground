# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PLATEAU（国土交通省の3D都市モデル）オープンデータをPythonで扱う学習・分析プロジェクト。
現在は周南市（コード: 35215）のデータを中心に分析中。

## Commands

```bash
# 実行
uv run python main.py              # API基本操作のデモ
uv run python explore_shunan.py    # 周南市データの探索
uv run python analyze_shunan.py    # 周南市建物データの分析・可視化 → output/ に結果出力

# 依存パッケージ
uv sync                            # インストール
uv add <package>                   # パッケージ追加

# 開発
uv run ruff check .                # Lint
uv run pytest                      # テスト
uv run jupyter notebook            # Jupyter起動
```

## Architecture

スクリプトベースの構成。共通のライブラリモジュールは未分離。

- `main.py` — PLATEAU API の基本操作関数（`get_datasets`, `get_citygml_files`, `graphql_query`, `search_city_datasets`）
- `explore_shunan.py` — 周南市データのステップバイステップ探索
- `analyze_shunan.py` — CityGMLダウンロード→XMLパース→GeoDataFrame変換→統計分析→可視化のパイプライン
- `docs/` — PLATEAU学習資料（API仕様、ライブラリ比較、メッシュコード解説など）
- `map_shunan.py` — foliumによるインタラクティブ地図生成
- `flood_shunan.py` — 洪水浸水想定区域の分析（8河川L2データ）
- `disaster_shunan.py` — 防災アクセシビリティ分析（避難施設×洪水×建物）
- `view3d_shunan.py` — pydeck 3Dビュー（建物＋洪水）
- `view3d_full_shunan.py` — フル3Dビュー（建物＋土地利用＋植生＋都市設備＋洪水）
- `export_td_shunan.py` — TouchDesigner用エクスポート（OBJ＋CSV、EPSG:2445ローカルメートル座標）
- `docs/` — PLATEAU学習資料（API仕様、ライブラリ比較、メッシュコード解説、ハンズオンログなど）
- `output/` — 分析結果（GeoJSON, PNG, HTML）の出力先
- `output/touchdesigner/` — TouchDesigner用データ（OBJ, CSV）
- `data/` — CKANからダウンロードしたGeoJSON（gitignored）

## PLATEAU API

ベースURL: `https://api.plateauview.mlit.go.jp`（認証不要）

- `GET /datacatalog/plateau-datasets` — 全データセット一覧（レスポンスは `{"datasets": [...]}` 形式）
- `GET /datacatalog/citygml/m:{mesh_code}?types=bldg` — CityGMLファイルURL検索（レスポンスは `{"cities": [...]}` 形式）
- `POST /datacatalog/graphql` — GraphQL（Relay形式ではなく直接リスト返却、`areaCodes`は複数形）
- `GET /citygml/attributes?url=...&id=...` — 地物属性取得（`id`パラメータ必須）

## Domain Notes

- CityGML座標は `(緯度, 経度, 高さ)` 順。Shapely/GeoJSON変換時は `(経度, 緯度)` に入れ替え必要
- メッシュコード: 1次(4桁)→2次(6桁)→3次(8桁)。周南市は1次メッシュ `5131`、中心部は2次メッシュ `513106`
- XML名前空間: `bldg`=建物, `uro`=都市オブジェクト拡張（BuildingDetailAttribute等）, `gml`=ジオメトリ
- matplotlib日本語表示: `plt.rcParams["font.family"] = "Hiragino Sans"`（macOS）

## Workflow

- セッションのやり取りで得た知見・手順は `docs/` に資料として保存する（毎セッション）
- git commit & push はこまめに行う
