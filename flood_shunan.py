"""
周南市の洪水浸水想定区域と建物データの重ね合わせ分析

使い方:
  uv run python flood_shunan.py

出力:
  output/shunan_flood_map.html    - 洪水×建物のインタラクティブ地図
  output/shunan_flood_stats.png   - 浸水ランク別の建物統計グラフ
  output/shunan_flood.geojson     - 洪水浸水区域のGeoJSON
"""

from pathlib import Path

import folium
import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import requests
from lxml import etree
from shapely.geometry import Polygon

matplotlib.use("Agg")
plt.rcParams["font.family"] = "Hiragino Sans"

BASE_URL = "https://api.plateauview.mlit.go.jp"
OUTPUT_DIR = Path("output")
BUILDINGS_PATH = OUTPUT_DIR / "shunan_buildings.geojson"

NS = {
    "core": "http://www.opengis.net/citygml/2.0",
    "wtr": "http://www.opengis.net/citygml/waterbody/2.0",
    "gml": "http://www.opengis.net/gml",
    "uro": "https://www.geospatial.jp/iur/uro/3.1",
}

# 浸水深ランクの定義
RANK_LABELS = {
    1: "0.5m未満",
    2: "0.5〜3.0m",
    3: "3.0〜5.0m",
    4: "5.0〜10.0m",
    5: "10.0〜20.0m",
    6: "20.0m以上",
}

RANK_COLORS = {
    1: "#ffffb2",
    2: "#fecc5c",
    3: "#fd8d3c",
    4: "#f03b20",
    5: "#bd0026",
    6: "#67001f",
}

# 河川名の日本語マッピング
RIVER_NAMES = {
    "suetakegawa_suetakegawa": "末武川",
    "saikoujigawa_saikoujigawa": "西光寺川",
    "tondagawa_tondagawa": "富田川",
    "yajigawa_yajigawa": "夜市川",
    "nishikigawa_nishikigawa": "錦川",
    "nishikigawa_shibukawa": "錦川水系渋川",
    "sabagawa_shimajigawa": "佐波川水系島地川",
    "shimatagawa_shimatagawa": "島田川",
}


def get_flood_files(mesh_code: str = "513106") -> list[dict]:
    """洪水CityGMLファイルURLを取得"""
    url = f"{BASE_URL}/datacatalog/citygml/m:{mesh_code}"
    response = requests.get(url, params={"types": "fld"})
    response.raise_for_status()
    data = response.json()

    for city in data.get("cities", []):
        if city["cityName"] == "周南市":
            return city["files"]["fld"]
    return []


def extract_river_name(file_url: str) -> str:
    """URLから河川名を抽出"""
    parts = file_url.split("/")
    for i, p in enumerate(parts):
        if p == "fld" and i + 2 < len(parts):
            key = parts[i + 2]
            return RIVER_NAMES.get(key, key)
    return "不明"


def extract_scale(file_url: str) -> str:
    """URLから規模を抽出（L1=計画規模, L2=想定最大規模）"""
    if "_l1_" in file_url:
        return "L1（計画規模）"
    if "_l2_" in file_url:
        return "L2（想定最大規模）"
    return "不明"


def parse_flood_zone(waterbody_elem, river: str, scale: str) -> dict | None:
    """WaterBody要素から浸水区域データを抽出"""
    risk = waterbody_elem.find(".//uro:RiverFloodingRiskAttribute", NS)
    rank_text = risk.findtext("uro:rank", namespaces=NS) if risk is not None else None
    rank = int(rank_text) if rank_text else None

    # ジオメトリ取得（lod1MultiSurface）
    pos_lists = waterbody_elem.findall(".//gml:posList", NS)
    polygons = []
    for pl in pos_lists:
        coords_text = pl.text.strip().split()
        points = []
        for i in range(0, len(coords_text), 3):
            lat = float(coords_text[i])
            lng = float(coords_text[i + 1])
            points.append((lng, lat))
        if len(points) >= 3:
            polygons.append(Polygon(points))

    if not polygons:
        return None

    # 複数ポリゴンの場合は最大のものを採用
    geometry = max(polygons, key=lambda p: p.area)

    return {
        "river": river,
        "scale": scale,
        "rank": rank,
        "rank_label": RANK_LABELS.get(rank, "不明"),
        "geometry": geometry,
    }


def download_flood_data(files: list[dict], scale_filter: str = "_l2_") -> list[dict]:
    """洪水CityGMLをダウンロードしてパース（デフォルトはL2=想定最大規模）"""
    target_files = [f for f in files if scale_filter in f["url"]]
    print(f"  対象ファイル: {len(target_files)}件（{scale_filter}）")

    zones = []
    for i, f in enumerate(target_files):
        river = extract_river_name(f["url"])
        scale = extract_scale(f["url"])
        print(f"  [{i + 1}/{len(target_files)}] {river} メッシュ{f['code']}...")

        response = requests.get(f["url"])
        response.raise_for_status()
        root = etree.fromstring(response.content)

        members = root.findall("core:cityObjectMember", NS)
        count = 0
        for m in members:
            wb = m[0]
            zone = parse_flood_zone(wb, river, scale)
            if zone is not None:
                zones.append(zone)
                count += 1

        print(f"    → {count}区域")

    return zones


def analyze_overlap(buildings: gpd.GeoDataFrame, flood: gpd.GeoDataFrame):
    """建物と浸水区域の重ね合わせ分析"""
    print("\n" + "=" * 60)
    print("洪水浸水 × 建物 重ね合わせ分析")
    print("=" * 60)

    # 空間結合
    affected = gpd.sjoin(buildings, flood, how="inner", predicate="intersects")

    total = len(buildings)
    affected_count = len(affected["gml_id"].unique())
    print(f"\n総建物数: {total}棟")
    print(f"浸水想定区域内の建物: {affected_count}棟 ({affected_count / total * 100:.1f}%)")

    # ランク別集計
    if "rank" in affected.columns:
        print("\n--- 浸水深ランク別の建物数 ---")
        # 建物ごとに最大ランク（最も深い浸水）を取得
        worst = affected.groupby("gml_id")["rank"].max().reset_index()
        for rank in sorted(worst["rank"].dropna().unique()):
            r = int(rank)
            count = len(worst[worst["rank"] == rank])
            label = RANK_LABELS.get(r, "不明")
            bar = "█" * min(count, 50)
            print(f"  ランク{r}（{label}）: {count}棟 {bar}")

    # 河川別集計
    if "river" in affected.columns:
        print("\n--- 河川別の影響建物数 ---")
        river_counts = affected.groupby("river")["gml_id"].nunique().sort_values(ascending=False)
        for river, count in river_counts.items():
            print(f"  {river}: {count}棟")

    return affected


def visualize_flood(
    buildings: gpd.GeoDataFrame,
    flood: gpd.GeoDataFrame,
    affected: gpd.GeoDataFrame,
):
    """可視化"""
    OUTPUT_DIR.mkdir(exist_ok=True)

    # --- 1. matplotlib 統計グラフ ---
    if "rank" in affected.columns:
        worst = affected.groupby("gml_id")["rank"].max().reset_index()
        rank_counts = worst["rank"].value_counts().sort_index()

        fig, axes = plt.subplots(1, 2, figsize=(14, 6))

        # 浸水ランク別棟数
        colors = [RANK_COLORS.get(int(r), "#999") for r in rank_counts.index]
        labels = [f"ランク{int(r)}\n{RANK_LABELS.get(int(r), '')}" for r in rank_counts.index]
        axes[0].bar(labels, rank_counts.values, color=colors, edgecolor="white")
        axes[0].set_ylabel("建物棟数")
        axes[0].set_title("浸水深ランク別の建物数")

        # 浸水 vs 非浸水の円グラフ
        affected_ids = set(affected["gml_id"].unique())
        safe_count = len(buildings) - len(affected_ids)
        axes[1].pie(
            [len(affected_ids), safe_count],
            labels=[f"浸水区域内\n{len(affected_ids)}棟", f"浸水区域外\n{safe_count}棟"],
            colors=["#f03b20", "#4daf4a"],
            autopct="%1.1f%%",
            startangle=90,
        )
        axes[1].set_title("建物の浸水リスク割合")

        fig.suptitle("周南市 洪水浸水想定区域 × 建物分析", fontsize=14)
        fig.tight_layout()
        path = OUTPUT_DIR / "shunan_flood_stats.png"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        print(f"\n保存: {path}")
        plt.close()

    # --- 2. folium 地図 ---
    center_lat = buildings.geometry.centroid.y.mean()
    center_lng = buildings.geometry.centroid.x.mean()

    m = folium.Map(location=[center_lat, center_lng], zoom_start=14)

    folium.TileLayer(
        tiles="https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png",
        attr='<a href="https://maps.gsi.go.jp/development/ichiran.html">国土地理院</a>',
        name="国土地理院（淡色）",
    ).add_to(m)

    # 浸水区域レイヤー
    flood_layer = folium.FeatureGroup(name="洪水浸水想定区域")
    for _, row in flood.iterrows():
        rank = int(row["rank"]) if pd.notna(row["rank"]) else 0
        color = RANK_COLORS.get(rank, "#999999")
        label = RANK_LABELS.get(rank, "不明")

        folium.GeoJson(
            row.geometry.__geo_interface__,
            style_function=lambda _feat, c=color: {
                "fillColor": c,
                "color": c,
                "weight": 1,
                "fillOpacity": 0.4,
            },
            tooltip=f"{row['river']} {row['scale']}<br>浸水深: {label}",
        ).add_to(flood_layer)
    flood_layer.add_to(m)

    # 建物レイヤー（浸水区域内は赤、外はグレー）
    affected_ids = set(affected["gml_id"].unique()) if len(affected) > 0 else set()

    building_layer = folium.FeatureGroup(name="建物")
    for _, row in buildings.iterrows():
        is_affected = row["gml_id"] in affected_ids
        color = "#e31a1c" if is_affected else "#666666"
        opacity = 0.8 if is_affected else 0.3

        tooltip_text = f"{'⚠ 浸水区域内' if is_affected else '浸水区域外'}"
        if pd.notna(row.get("measured_height")):
            tooltip_text += f"<br>高さ: {row['measured_height']}m"
        if row.get("address"):
            tooltip_text += f"<br>{row['address']}"

        folium.GeoJson(
            row.geometry.__geo_interface__,
            style_function=lambda _feat, c=color, o=opacity: {
                "fillColor": c,
                "color": "#333",
                "weight": 0.3,
                "fillOpacity": o,
            },
            tooltip=tooltip_text,
        ).add_to(building_layer)
    building_layer.add_to(m)

    # 凡例
    legend_html = """
    <div style="position:fixed; bottom:30px; left:30px; z-index:1000;
                background:white; padding:10px; border-radius:5px;
                border:2px solid grey; font-size:12px; line-height:1.6;">
        <b>浸水深ランク</b><br>
        <span style="background:#ffffb2;padding:2px 8px;">ランク1</span> 0.5m未満<br>
        <span style="background:#fecc5c;padding:2px 8px;">ランク2</span> 0.5〜3.0m<br>
        <span style="background:#fd8d3c;padding:2px 8px;color:white;">ランク3</span> 3.0〜5.0m<br>
        <span style="background:#f03b20;padding:2px 8px;color:white;">ランク4</span> 5.0〜10.0m<br>
        <span style="background:#bd0026;padding:2px 8px;color:white;">ランク5</span> 10.0〜20.0m<br>
        <hr style="margin:4px 0;">
        <b>建物</b><br>
        <span style="background:#e31a1c;padding:2px 8px;color:white;">■</span> 浸水区域内<br>
        <span style="background:#666;padding:2px 8px;color:white;">■</span> 浸水区域外<br>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
    folium.LayerControl().add_to(m)

    path = OUTPUT_DIR / "shunan_flood_map.html"
    m.save(str(path))
    print(f"保存: {path}")


def main():
    print("=" * 60)
    print("周南市 洪水浸水想定区域 × 建物 分析")
    print("=" * 60)

    # 建物データ読み込み
    print("\n[1/4] 建物データ読み込み...")
    if not BUILDINGS_PATH.exists():
        print(f"エラー: {BUILDINGS_PATH} が見つかりません")
        print("先に analyze_shunan.py を実行してください")
        return
    buildings = gpd.read_file(BUILDINGS_PATH)
    print(f"  建物数: {len(buildings)}棟")

    # 洪水データ取得
    print("\n[2/4] 洪水浸水想定区域データ取得中...")
    files = get_flood_files("513106")
    print(f"  洪水ファイル数: {len(files)}")
    zones = download_flood_data(files, scale_filter="_l2_")
    print(f"\n  合計浸水区域: {len(zones)}区域")

    # GeoDataFrameに変換
    print("\n[3/4] 空間分析...")
    flood = gpd.GeoDataFrame(zones, geometry="geometry", crs="EPSG:4326")

    # GeoJSON保存
    OUTPUT_DIR.mkdir(exist_ok=True)
    flood_path = OUTPUT_DIR / "shunan_flood.geojson"
    flood.to_file(flood_path, driver="GeoJSON")
    print(f"  保存: {flood_path}")

    # 重ね合わせ分析
    affected = analyze_overlap(buildings, flood)

    # 可視化
    print("\n[4/4] 可視化...")
    visualize_flood(buildings, flood, affected)

    print("\n" + "=" * 60)
    print("完了!")
    print("=" * 60)
    print("""
output/ フォルダに以下のファイルが生成されました:
  - shunan_flood_map.html   : 洪水×建物のインタラクティブ地図
  - shunan_flood_stats.png  : 浸水ランク別建物統計グラフ
  - shunan_flood.geojson    : 洪水浸水区域データ
""")


if __name__ == "__main__":
    main()
