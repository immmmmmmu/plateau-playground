"""
周南市 フル3Dビュー

建物 + 土地利用 + 植生 + 都市設備 + 洪水浸水区域 を重ねた3D表示

使い方:
  uv run python view3d_full_shunan.py

出力:
  output/shunan_3d_full.html
"""

import json
from collections import Counter
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pydeck as pdk
import requests
from lxml import etree
from shapely.geometry import Point, Polygon

BASE_URL = "https://api.plateauview.mlit.go.jp"
OUTPUT_DIR = Path("output")

NS = {
    "core": "http://www.opengis.net/citygml/2.0",
    "luse": "http://www.opengis.net/citygml/landuse/2.0",
    "veg": "http://www.opengis.net/citygml/vegetation/2.0",
    "frn": "http://www.opengis.net/citygml/cityfurniture/2.0",
    "tran": "http://www.opengis.net/citygml/transportation/2.0",
    "gml": "http://www.opengis.net/gml",
    "uro": "https://www.geospatial.jp/iur/uro/3.1",
}

# 土地利用コードと色
LUSE_STYLES = {
    "201": {"name": "田", "color": [180, 220, 120]},
    "202": {"name": "畑", "color": [200, 230, 100]},
    "203": {"name": "果樹園", "color": [160, 200, 80]},
    "204": {"name": "その他農用地", "color": [190, 210, 110]},
    "205": {"name": "山林", "color": [50, 130, 50]},
    "211": {"name": "建物用地", "color": [200, 150, 150]},
    "212": {"name": "道路用地", "color": [180, 180, 180]},
    "213": {"name": "公共空地", "color": [170, 210, 170]},
    "214": {"name": "鉄道用地", "color": [150, 150, 170]},
    "215": {"name": "港湾用地", "color": [130, 160, 200]},
    "216": {"name": "空港用地", "color": [170, 170, 190]},
    "217": {"name": "防衛施設用地", "color": [160, 140, 140]},
    "219": {"name": "公的施設用地", "color": [180, 180, 200]},
    "221": {"name": "工業用地", "color": [180, 130, 180]},
    "222": {"name": "住宅用地", "color": [230, 200, 160]},
    "223": {"name": "ゴルフ場", "color": [100, 180, 100]},
    "231": {"name": "河川", "color": [100, 150, 230]},
}


def get_files(mesh: str, data_type: str) -> list[dict]:
    """CityGMLファイルURL取得"""
    r = requests.get(f"{BASE_URL}/datacatalog/citygml/m:{mesh}", params={"types": data_type})
    r.raise_for_status()
    for city in r.json().get("cities", []):
        if city["cityName"] == "周南市":
            return city["files"].get(data_type, [])
    return []


def parse_polygons(elem) -> list[Polygon]:
    """要素内のポリゴンを全て取得"""
    polygons = []
    for pl in elem.findall(".//gml:posList", NS):
        coords = pl.text.strip().split()
        points = []
        for i in range(0, len(coords), 3):
            points.append((float(coords[i + 1]), float(coords[i])))
        if len(points) >= 3:
            polygons.append(Polygon(points))
    return polygons


def parse_centroid(elem) -> Point | None:
    """要素の重心座標を取得"""
    polys = parse_polygons(elem)
    if polys:
        largest = max(polys, key=lambda p: p.area)
        return largest.centroid
    return None


def load_land_use(mesh: str = "513106") -> gpd.GeoDataFrame:
    """土地利用データをパース"""
    files = get_files(mesh, "luse")
    records = []
    for f in files:
        r = requests.get(f["url"])
        root = etree.fromstring(r.content)
        for m in root.findall("core:cityObjectMember", NS):
            elem = m[0]
            cls = elem.findtext("luse:class", namespaces=NS) or "999"
            polys = parse_polygons(elem)
            if polys:
                style = LUSE_STYLES.get(cls, {"name": f"コード{cls}", "color": [150, 150, 150]})
                for poly in polys:
                    records.append({
                        "class": cls,
                        "name": style["name"],
                        "color": style["color"],
                        "geometry": poly,
                    })
    return gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:4326")


def load_vegetation(mesh: str = "513106") -> gpd.GeoDataFrame:
    """植生データをパース"""
    files = get_files(mesh, "veg")
    records = []
    for f in files:
        r = requests.get(f["url"])
        root = etree.fromstring(r.content)
        for m in root.findall("core:cityObjectMember", NS):
            elem = m[0]
            height = elem.findtext("veg:averageHeight", namespaces=NS)
            centroid = parse_centroid(elem)
            if centroid is not None:
                records.append({
                    "height": float(height) if height else 3.0,
                    "geometry": centroid,
                })
    return gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:4326")


def load_furniture(mesh: str = "513106") -> gpd.GeoDataFrame:
    """都市設備データをパース"""
    frn_names = {
        "1000": "交通施設", "1010": "道路付属物",
        "1020": "標識", "1030": "照明施設",
    }
    files = get_files(mesh, "frn")
    records = []
    for f in files:
        r = requests.get(f["url"])
        root = etree.fromstring(r.content)
        for m in root.findall("core:cityObjectMember", NS):
            elem = m[0]
            cls = elem.findtext("frn:class", namespaces=NS) or "9999"
            centroid = parse_centroid(elem)
            if centroid is not None:
                records.append({
                    "class": cls,
                    "name": frn_names.get(cls, f"設備{cls}"),
                    "geometry": centroid,
                })
    return gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:4326")


def build_layers(
    buildings_gdf: gpd.GeoDataFrame,
    luse_gdf: gpd.GeoDataFrame,
    veg_gdf: gpd.GeoDataFrame,
    frn_gdf: gpd.GeoDataFrame,
    flood_gdf: gpd.GeoDataFrame | None,
) -> list:
    """pydeckレイヤーを構築"""
    layers = []

    # --- 土地利用（地面） ---
    luse_features = json.loads(luse_gdf.to_json())
    for feat in luse_features["features"]:
        c = feat["properties"]["color"]
        feat["properties"]["fill_color"] = c + [140]
    layers.append(pdk.Layer(
        "GeoJsonLayer",
        data=luse_features,
        get_fill_color="properties.fill_color",
        get_line_color=[100, 100, 100, 80],
        line_width_min_pixels=0.5,
        extruded=False,
        pickable=True,
    ))

    # --- 洪水浸水区域 ---
    if flood_gdf is not None and len(flood_gdf) > 0:
        flood_features = json.loads(flood_gdf.to_json())
        rank_colors = {
            1: [255, 255, 178, 120], 2: [254, 204, 92, 140],
            3: [253, 141, 60, 160], 4: [240, 59, 32, 180], 5: [189, 0, 38, 200],
        }
        depth_map = {1: 0.5, 2: 2, 3: 4, 4: 7, 5: 15}
        for feat in flood_features["features"]:
            rank = int(feat["properties"].get("rank") or 1)
            feat["properties"]["flood_color"] = rank_colors.get(rank, [150, 150, 200, 100])
            feat["properties"]["flood_height"] = depth_map.get(rank, 1)
        layers.append(pdk.Layer(
            "GeoJsonLayer",
            data=flood_features,
            get_elevation="properties.flood_height",
            elevation_scale=1,
            extruded=True,
            get_fill_color="properties.flood_color",
            pickable=True,
        ))

    # --- 建物3D ---
    bldg_features = json.loads(buildings_gdf.to_json())
    for feat in bldg_features["features"]:
        h = feat["properties"].get("measured_height") or 3
        feat["properties"]["height"] = float(h)
        # 用途で色分け
        usage = feat["properties"].get("usage") or ""
        if usage in ("401", "402", "403"):  # 商業系
            feat["properties"]["fill_color"] = [70, 130, 220, 210]
        elif usage in ("411", "412", "413", "414"):  # 住居系
            feat["properties"]["fill_color"] = [230, 180, 100, 210]
        elif usage in ("431", "432", "433", "434"):  # 工業系
            feat["properties"]["fill_color"] = [180, 100, 180, 210]
        elif usage in ("451", "452"):  # 公共系
            feat["properties"]["fill_color"] = [100, 200, 150, 210]
        else:
            feat["properties"]["fill_color"] = [200, 200, 200, 200]
    layers.append(pdk.Layer(
        "GeoJsonLayer",
        data=bldg_features,
        get_elevation="properties.height",
        elevation_scale=1,
        extruded=True,
        wireframe=True,
        get_fill_color="properties.fill_color",
        get_line_color=[60, 60, 60, 120],
        line_width_min_pixels=1,
        pickable=True,
        auto_highlight=True,
    ))

    # --- 植生（緑の柱） ---
    veg_data = [{
        "position": [row.geometry.x, row.geometry.y],
        "height": max(row["height"] * 5, 3),  # 見やすくスケール
    } for _, row in veg_gdf.iterrows()]
    layers.append(pdk.Layer(
        "ColumnLayer",
        data=veg_data,
        get_position="position",
        get_elevation="height",
        elevation_scale=1,
        radius=3,
        get_fill_color=[40, 160, 40, 180],
        pickable=True,
    ))

    # --- 都市設備（光る点） ---
    frn_data = [{
        "position": [row.geometry.x, row.geometry.y],
        "name": row["name"],
    } for _, row in frn_gdf.iterrows()]
    layers.append(pdk.Layer(
        "ScatterplotLayer",
        data=frn_data,
        get_position="position",
        get_radius=4,
        get_fill_color=[255, 230, 100, 220],
        pickable=True,
    ))

    return layers


def main():
    print("=" * 60)
    print("周南市 フル3Dビュー")
    print("=" * 60)

    # 建物
    print("\n[1/5] 建物データ読み込み...")
    buildings = gpd.read_file(OUTPUT_DIR / "shunan_buildings.geojson")
    print(f"  建物: {len(buildings)}棟")

    # 洪水
    flood = None
    flood_path = OUTPUT_DIR / "shunan_flood.geojson"
    if flood_path.exists():
        print("\n[2/5] 洪水データ読み込み...")
        flood = gpd.read_file(flood_path)
        print(f"  洪水区域: {len(flood)}区域")
    else:
        print("\n[2/5] 洪水データなし（スキップ）")

    # 土地利用
    print("\n[3/5] 土地利用データ取得中...")
    luse = load_land_use()
    print(f"  土地利用: {len(luse)}区画")
    counts = Counter(luse["name"])
    for name, count in counts.most_common(5):
        print(f"    {name}: {count}")

    # 植生
    print("\n[4/5] 植生データ取得中...")
    veg = load_vegetation()
    print(f"  植生: {len(veg)}件")

    # 都市設備
    print("\n[5/5] 都市設備データ取得中...")
    frn = load_furniture()
    print(f"  都市設備: {len(frn)}件")
    frn_counts = Counter(frn["name"])
    for name, count in frn_counts.most_common():
        print(f"    {name}: {count}")

    # レイヤー構築
    print("\n3Dビュー生成中...")
    layers = build_layers(buildings, luse, veg, frn, flood)

    # ビュー設定
    center_lng = (buildings.geometry.bounds["minx"].min() + buildings.geometry.bounds["maxx"].max()) / 2
    center_lat = (buildings.geometry.bounds["miny"].min() + buildings.geometry.bounds["maxy"].max()) / 2

    view = pdk.ViewState(
        latitude=center_lat,
        longitude=center_lng,
        zoom=14.5,
        pitch=50,
        bearing=-30,
    )

    tooltip = {
        "html": """
        <div style="font-family:sans-serif; padding:4px;">
            <b>{name}</b><br/>
            高さ: {height}m / 階数: {storeys_above}<br/>
            住所: {address}<br/>
            延床: {total_floor_area}m²
        </div>
        """,
        "style": {"backgroundColor": "rgba(0,0,0,0.75)", "color": "white"},
    }

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view,
        tooltip=tooltip,
        map_provider="carto",
        map_style="dark",
    )

    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / "shunan_3d_full.html"
    deck.to_html(str(path))

    print(f"\n保存: {path}")
    print("""
ブラウザで開いてください: open output/shunan_3d_full.html

レイヤー構成:
  🟫 地面 = 土地利用（色分け: 田/畑/山林/住宅/港湾/工業...）
  🟦🟨🟪 建物3D = 用途で色分け（青=商業, 黄=住居, 紫=工業, 緑=公共, 灰=その他）
  🟢 緑の柱 = 植生（高さ×5倍で表示）
  🟡 黄色の点 = 都市設備（照明・標識・交通施設）
  🟧 半透明 = 洪水浸水想定区域（浸水深で高さ変化）

操作: 右ドラッグで回転、スクロールでズーム、ホバーで情報表示
""")


if __name__ == "__main__":
    main()
