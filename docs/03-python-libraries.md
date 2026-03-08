# Python ライブラリ

## 1. plateaukit（推奨・汎用）

- GitHub: https://github.com/ozekik/plateaukit
- PyPI: https://pypi.org/project/plateaukit/
- ライセンス: MIT

```bash
pip install 'plateaukit[all]'
```

### 機能
- データセットの検索・ダウンロード・管理
- CityGML → GeoJSON / CityJSON 変換（並列処理）
- ZIPアーカイブから直接処理（展開不要）
- JupyterLab/Notebook での3D可視化（LOD1/LOD2）
- Java不要

### 基本的な使い方

```python
import plateaukit

# データセット一覧を取得
datasets = plateaukit.datasets()

# 特定の都市のデータを追加
plateaukit.install("plateau-13100-tokyo23ku-2023")

# CityGML → GeoJSON 変換
plateaukit.convert(
    "plateau-13100-tokyo23ku-2023",
    output="buildings.geojson",
    types=["bldg"]
)
```

## 2. PlateauUtils（公式）

- GitHub: https://github.com/Project-PLATEAU/PlateauUtils
- GitHub（eukarya拡張版）: https://github.com/eukarya-inc/plateauutils
- ライセンス: Apache 2.0

```bash
pip install plateauutils
```

### モジュール

| モジュール | 目的 |
|-----------|------|
| `parser` | CityGML/MVTをPythonデータ構造に変換（numpy, pandas, shapely） |
| `flood_converter` | 浸水データを3DTiles/PNG/XYZタイルに変換 |
| `mesh_geocorder` | ポリゴン → JISメッシュコード変換 |
| `tile_list` | ポリゴン → タイル座標変換 |

Google Colab環境向けに設計。大規模データセットには12.7GB以上のRAMが必要。

## 3. plateaupy（3D可視化特化）

- GitHub: https://github.com/AcculusSasao/plateaupy
- ライセンス: MIT

```bash
git clone --recursive https://github.com/AcculusSasao/plateaupy.git
pip install -r requirements.txt

# メッシュエリア 533925 の建物を表示
python appviewer.py -loc 533925 -k 0
```

CityGMLをパースしてOpen3Dで描画、またはBlenderにエクスポート。
`bldg`, `dem`, `tran` を LOD 0/1/2 でサポート。

## 4. PLATEAU-GIS-Converter（Rust CLI）

- GitHub: https://github.com/MIERUNE/PLATEAU-GIS-Converter

CityGML → 3D Tiles / MVT / GeoPackage 変換。
Rust製だがPythonパイプラインの前処理ツールとして活用できる。

## ライブラリ選定ガイド

| やりたいこと | 推奨ライブラリ |
|-------------|---------------|
| GeoJSONに変換して分析 | plateaukit |
| CityGMLの属性をパース | plateauutils |
| 3D可視化 | plateaupy |
| 大量変換バッチ処理 | PLATEAU-GIS-Converter |
| Jupyter上でインタラクティブ | plateaukit |
| 浸水データ処理 | plateauutils |
