"""
周南市の建物データをダウンロード・分析するハンズオン

使い方:
  uv run python analyze_shunan.py

処理の流れ:
  1. 周南市中心部（2次メッシュ 513106）のCityGMLファイルURLを取得
  2. 数メッシュ分のCityGMLをダウンロードしてパース
  3. 建物データをDataFrameに変換
  4. 統計分析・可視化
"""

import json
from pathlib import Path

import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import requests
from lxml import etree
from shapely.geometry import Polygon

matplotlib.use("Agg")  # GUI不要のバックエンド
plt.rcParams["font.family"] = "Hiragino Sans"

# --- 定数 ---
BASE_URL = "https://api.plateauview.mlit.go.jp"
SHUNAN_CODE = "35215"
OUTPUT_DIR = Path("output")
NS = {
    "core": "http://www.opengis.net/citygml/2.0",
    "bldg": "http://www.opengis.net/citygml/building/2.0",
    "gml": "http://www.opengis.net/gml",
    "uro": "https://www.geospatial.jp/iur/uro/3.1",
    "xAL": "urn:oasis:names:tc:ciq:xsdschema:xAL:2.0",
}


def get_citygml_file_urls(mesh_code: str) -> list[dict]:
    """メッシュコードから周南市のCityGMLファイルURL一覧を取得"""
    url = f"{BASE_URL}/datacatalog/citygml/m:{mesh_code}"
    response = requests.get(url, params={"types": "bldg"})
    response.raise_for_status()
    data = response.json()

    for city in data.get("cities", []):
        if city["cityName"] == "周南市":
            return city["files"]["bldg"]
    return []


def parse_building(building_elem) -> dict | None:
    """CityGMLのBuilding要素から属性を抽出"""
    gml_id = building_elem.get("{http://www.opengis.net/gml}id")

    def text(xpath: str) -> str | None:
        elem = building_elem.find(xpath, NS)
        if elem is not None and elem.text:
            return elem.text.strip()
        return None

    # 基本属性
    record = {
        "gml_id": gml_id,
        "class": text("bldg:class"),
        "usage": text("bldg:usage"),
        "measured_height": text("bldg:measuredHeight"),
        "storeys_above": text("bldg:storeysAboveGround"),
        "storeys_below": text("bldg:storeysBelowGround"),
        "year_of_construction": text("bldg:yearOfConstruction"),
    }

    # 詳細属性
    detail = building_elem.find(".//uro:BuildingDetailAttribute", NS)
    if detail is not None:
        record["total_floor_area"] = text(".//uro:totalFloorArea")
        record["footprint_area"] = text(".//uro:buildingFootprintArea")
        record["structure_type"] = text(".//uro:buildingStructureType")
        record["land_use_type"] = text(".//uro:landUseType")
        record["building_height"] = text(".//uro:buildingHeight")

    # ID属性
    bid = building_elem.find(".//uro:BuildingIDAttribute", NS)
    if bid is not None:
        record["building_id"] = text(".//uro:buildingID")

    # 住所
    locality = building_elem.find(".//xAL:LocalityName", NS)
    if locality is not None and locality.text:
        record["address"] = locality.text.strip()

    # 座標（LOD1 Solid の外形からフットプリントを取得）
    pos_lists = building_elem.findall(".//gml:posList", NS)
    if pos_lists:
        coords_text = pos_lists[0].text.strip().split()
        # CityGMLは (lat, lng, height) の順
        points = []
        for i in range(0, len(coords_text), 3):
            lat = float(coords_text[i])
            lng = float(coords_text[i + 1])
            points.append((lng, lat))  # GeoJSON/Shapelyは (lng, lat)
        if len(points) >= 3:
            record["geometry"] = Polygon(points)

    return record


def download_and_parse(file_urls: list[dict], max_files: int = 10) -> list[dict]:
    """CityGMLファイルをダウンロードしてパース"""
    buildings = []
    targets = file_urls[:max_files]

    for i, f in enumerate(targets):
        print(f"  [{i + 1}/{len(targets)}] メッシュ {f['code']} をダウンロード中...")
        response = requests.get(f["url"])
        response.raise_for_status()

        root = etree.fromstring(response.content)
        bldg_elems = root.findall(".//bldg:Building", NS)

        for elem in bldg_elems:
            record = parse_building(elem)
            if record is not None:
                record["mesh_code"] = f["code"]
                buildings.append(record)

        print(f"    → {len(bldg_elems)}棟の建物を取得")

    return buildings


def to_geodataframe(buildings: list[dict]) -> gpd.GeoDataFrame:
    """建物リストをGeoDataFrameに変換"""
    records_with_geom = [b for b in buildings if b.get("geometry") is not None]
    records_without_geom = [b for b in buildings if b.get("geometry") is None]

    if records_without_geom:
        print(f"  ※ ジオメトリなし: {len(records_without_geom)}棟（スキップ）")

    gdf = gpd.GeoDataFrame(records_with_geom, geometry="geometry", crs="EPSG:4326")

    # 数値カラムを変換
    numeric_cols = [
        "measured_height",
        "storeys_above",
        "storeys_below",
        "total_floor_area",
        "footprint_area",
        "building_height",
    ]
    for col in numeric_cols:
        if col in gdf.columns:
            gdf[col] = pd.to_numeric(gdf[col], errors="coerce")

    return gdf


def analyze(gdf: gpd.GeoDataFrame):
    """建物データの統計分析"""
    print("\n" + "=" * 60)
    print("分析結果")
    print("=" * 60)

    print(f"\n総建物数: {len(gdf)}棟")
    print(f"カラム: {list(gdf.columns)}")

    # 高さの統計
    heights = gdf["measured_height"].dropna()
    if len(heights) > 0:
        print(f"\n--- 建物高さ (measured_height) ---")
        print(f"  平均: {heights.mean():.1f}m")
        print(f"  中央値: {heights.median():.1f}m")
        print(f"  最大: {heights.max():.1f}m")
        print(f"  最小: {heights.min():.1f}m")

    # 階数の分布
    storeys = gdf["storeys_above"].dropna()
    if len(storeys) > 0:
        print(f"\n--- 地上階数の分布 ---")
        counts = storeys.value_counts().sort_index()
        for s, c in counts.items():
            bar = "█" * min(int(c / 2), 50)
            print(f"  {int(s):2d}階: {c:4.0f}棟 {bar}")

    # 住所の分布
    if "address" in gdf.columns:
        addrs = gdf["address"].dropna()
        if len(addrs) > 0:
            print(f"\n--- 住所（上位10件） ---")
            for addr, count in addrs.value_counts().head(10).items():
                print(f"  {addr}: {count}棟")

    # 延床面積の統計
    floor_area = gdf["total_floor_area"].dropna()
    floor_area = floor_area[floor_area > 0]
    if len(floor_area) > 0:
        print(f"\n--- 延床面積 (total_floor_area) ---")
        print(f"  平均: {floor_area.mean():.0f}m2")
        print(f"  中央値: {floor_area.median():.0f}m2")
        print(f"  最大: {floor_area.max():.0f}m2")


def visualize(gdf: gpd.GeoDataFrame):
    """建物データを可視化して画像保存"""
    OUTPUT_DIR.mkdir(exist_ok=True)

    # 1. 建物フットプリント（高さで色分け）
    fig, ax = plt.subplots(figsize=(12, 10))
    heights = gdf["measured_height"].dropna()
    if len(heights) > 0:
        gdf.plot(
            column="measured_height",
            ax=ax,
            legend=True,
            legend_kwds={"label": "建物高さ (m)"},
            cmap="YlOrRd",
            missing_kwds={"color": "lightgrey"},
        )
    else:
        gdf.plot(ax=ax, color="steelblue")
    ax.set_title("周南市 建物フットプリント（高さで色分け）")
    ax.set_xlabel("経度")
    ax.set_ylabel("緯度")
    path1 = OUTPUT_DIR / "shunan_buildings_height.png"
    fig.savefig(path1, dpi=150, bbox_inches="tight")
    print(f"\n保存: {path1}")
    plt.close()

    # 2. 建物高さの分布ヒストグラム
    if len(heights) > 0:
        fig, ax = plt.subplots(figsize=(10, 6))
        heights.hist(bins=30, ax=ax, color="steelblue", edgecolor="white")
        ax.set_xlabel("建物高さ (m)")
        ax.set_ylabel("棟数")
        ax.set_title("周南市 建物高さの分布")
        path2 = OUTPUT_DIR / "shunan_height_distribution.png"
        fig.savefig(path2, dpi=150, bbox_inches="tight")
        print(f"保存: {path2}")
        plt.close()

    # 3. GeoJSON出力
    geojson_path = OUTPUT_DIR / "shunan_buildings.geojson"
    gdf.to_file(geojson_path, driver="GeoJSON")
    print(f"保存: {geojson_path}")


def main():
    print("=" * 60)
    print("周南市 建物データ分析")
    print("=" * 60)

    # Step 1: ファイルURL取得
    print("\n[1/4] CityGMLファイルURL取得中...")
    files = get_citygml_file_urls("513106")
    print(f"  周南市中心部（513106）: {len(files)}ファイル")

    # Step 2: ダウンロード & パース（最初の10ファイル）
    print("\n[2/4] CityGMLダウンロード & パース中...")
    buildings = download_and_parse(files, max_files=10)
    print(f"\n  合計: {len(buildings)}棟")

    # Step 3: GeoDataFrameに変換
    print("\n[3/4] GeoDataFrameに変換中...")
    gdf = to_geodataframe(buildings)
    print(f"  有効な建物: {len(gdf)}棟")

    # Step 4: 分析 & 可視化
    print("\n[4/4] 分析 & 可視化...")
    analyze(gdf)
    visualize(gdf)

    print("\n" + "=" * 60)
    print("完了!")
    print("=" * 60)
    print(f"""
output/ フォルダに以下のファイルが生成されました:
  - shunan_buildings_height.png  : 建物フットプリント地図
  - shunan_height_distribution.png : 高さの分布グラフ
  - shunan_buildings.geojson     : GeoJSONデータ

次にやれること:
  - max_files を増やしてより広い範囲を分析
  - folium で対話的な地図を生成
  - 洪水浸水想定区域データとの重ね合わせ
""")


if __name__ == "__main__":
    main()
