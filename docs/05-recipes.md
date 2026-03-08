# ユースケース別レシピ

## レシピ 1: 建物の高さ分布を可視化

```python
import geopandas as gpd
import matplotlib.pyplot as plt

# GeoJSON読み込み（事前にplateaukitで変換済み）
gdf = gpd.read_file("buildings.geojson")

# 高さ情報でフィルタリング（属性名はデータによって異なる）
if "measuredHeight" in gdf.columns:
    heights = gdf["measuredHeight"].dropna().astype(float)

    fig, ax = plt.subplots(figsize=(10, 6))
    heights.hist(bins=50, ax=ax)
    ax.set_xlabel("建物高さ (m)")
    ax.set_ylabel("棟数")
    ax.set_title("建物高さの分布")
    plt.savefig("height_distribution.png", dpi=150)
    plt.show()
```

## レシピ 2: 特定エリアの建物を抽出

```python
import geopandas as gpd
from shapely.geometry import box

# バウンディングボックスで範囲指定（経度min, 緯度min, 経度max, 緯度max）
# 例: 東京駅周辺
bbox = box(139.760, 35.678, 139.775, 35.685)

gdf = gpd.read_file("buildings.geojson")
gdf_clipped = gdf[gdf.geometry.intersects(bbox)]

print(f"抽出された建物: {len(gdf_clipped)}棟")
gdf_clipped.to_file("tokyo_station_area.geojson", driver="GeoJSON")
```

## レシピ 3: 洪水浸水想定区域と建物の重ね合わせ

```python
import geopandas as gpd

# 建物データ
buildings = gpd.read_file("buildings.geojson")

# 浸水想定区域データ
flood = gpd.read_file("flood_area.geojson")

# 座標系を統一
buildings = buildings.to_crs(epsg=4326)
flood = flood.to_crs(epsg=4326)

# 空間結合: 浸水区域内の建物を特定
affected = gpd.sjoin(buildings, flood, how="inner", predicate="intersects")
print(f"浸水想定区域内の建物: {len(affected)}棟")

# 可視化
fig, ax = plt.subplots(figsize=(12, 12))
flood.plot(ax=ax, alpha=0.3, color="blue", label="浸水区域")
affected.plot(ax=ax, color="red", markersize=1, label="影響建物")
ax.legend()
plt.savefig("flood_analysis.png", dpi=150)
```

## レシピ 4: API で建物属性を一括取得

```python
import requests
import json

BASE_URL = "https://api.plateauview.mlit.go.jp"

def get_citygml_files(mesh_code: str, types: str = "bldg") -> list[str]:
    """メッシュコードからCityGMLファイルURLを取得"""
    url = f"{BASE_URL}/datacatalog/citygml/m:{mesh_code}"
    response = requests.get(url, params={"types": types})
    response.raise_for_status()
    return response.json()

def get_attributes(citygml_url: str, gml_ids: list[str]) -> dict:
    """CityGMLファイルから地物属性を取得"""
    url = f"{BASE_URL}/citygml/attributes"
    params = {
        "url": citygml_url,
        "id": ",".join(gml_ids)
    }
    response = requests.get(url, params=params)
    response.raise_for_status()
    return response.json()

# 使用例
files = get_citygml_files("533946")
print(f"ファイル数: {len(files)}")

if files:
    # 最初のファイルから属性取得（IDは実際のデータに合わせる）
    attrs = get_attributes(files[0], ["BLD_example_id"])
    print(json.dumps(attrs, indent=2, ensure_ascii=False))
```

## レシピ 5: CityGMLをダウンロードしてローカルで処理

```python
import requests
import time

BASE_URL = "https://api.plateauview.mlit.go.jp"

def download_citygml_pack(file_urls: list[str], output_path: str):
    """CityGMLファイルをZIPでまとめてダウンロード"""

    # 1. パック作成リクエスト
    response = requests.post(
        f"{BASE_URL}/citygml/pack",
        json={"urls": file_urls}
    )
    response.raise_for_status()
    pack_id = response.json()["id"]
    print(f"パックID: {pack_id}")

    # 2. ステータスをポーリング
    while True:
        status_response = requests.get(f"{BASE_URL}/citygml/pack/{pack_id}/status")
        status_data = status_response.json()
        status = status_data["status"]
        progress = status_data.get("progress", 0)
        print(f"  ステータス: {status} ({progress:.0%})")

        if status == "succeeded":
            break
        elif status == "failed":
            raise RuntimeError("パック作成に失敗しました")

        time.sleep(5)

    # 3. ZIPダウンロード
    zip_response = requests.get(
        f"{BASE_URL}/citygml/pack/{pack_id}.zip",
        allow_redirects=True
    )
    zip_response.raise_for_status()

    with open(output_path, "wb") as f:
        f.write(zip_response.content)

    print(f"ダウンロード完了: {output_path}")

# 使用例
files = get_citygml_files("533946", types="bldg")
download_citygml_pack(files[:5], "chiyoda_bldg.zip")
```

## レシピ 6: GeoPandas で建物統計を集計

```python
import geopandas as gpd
import pandas as pd

gdf = gpd.read_file("buildings.geojson")

# 基本統計
print("=== 建物データの基本統計 ===")
print(f"総棟数: {len(gdf)}")
print(f"カラム: {list(gdf.columns)}")

# 高さの統計（属性名はデータ依存）
if "measuredHeight" in gdf.columns:
    heights = gdf["measuredHeight"].dropna().astype(float)
    print(f"\n=== 高さ統計 ===")
    print(f"平均: {heights.mean():.1f}m")
    print(f"最大: {heights.max():.1f}m")
    print(f"中央値: {heights.median():.1f}m")

# 用途別集計（属性名はデータ依存）
if "usage" in gdf.columns:
    print(f"\n=== 用途別棟数 ===")
    print(gdf["usage"].value_counts())

# 面積計算（メートル系に変換）
gdf_projected = gdf.to_crs(epsg=6677)  # JGD2011 平面直角座標
gdf_projected["area_m2"] = gdf_projected.geometry.area
print(f"\n=== 建築面積 ===")
print(f"平均: {gdf_projected['area_m2'].mean():.1f}m2")
print(f"合計: {gdf_projected['area_m2'].sum():.0f}m2")
```
