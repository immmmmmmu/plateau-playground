"""
周南市 防災アクセシビリティ分析

建物・洪水浸水想定区域・避難施設・緊急輸送道路を重ね合わせて
防災上のリスクと避難アクセスを分析する。

使い方:
  uv run python disaster_shunan.py

前提:
  - analyze_shunan.py を実行済み（output/shunan_buildings.geojson）
  - flood_shunan.py を実行済み（output/shunan_flood.geojson）
  - 関連データセットを展開済み（data/*.geojson）
"""

from pathlib import Path

import folium
import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.ops import nearest_points

matplotlib.use("Agg")
plt.rcParams["font.family"] = "Hiragino Sans"

DATA_DIR = Path("data")
OUTPUT_DIR = Path("output")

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


def load_data() -> dict[str, gpd.GeoDataFrame]:
    """全データを読み込み"""
    data = {}

    # 建物
    buildings_path = OUTPUT_DIR / "shunan_buildings.geojson"
    if not buildings_path.exists():
        raise FileNotFoundError(f"{buildings_path} が見つかりません。先に analyze_shunan.py を実行してください")
    data["buildings"] = gpd.read_file(buildings_path)

    # 洪水
    flood_path = OUTPUT_DIR / "shunan_flood.geojson"
    if not flood_path.exists():
        raise FileNotFoundError(f"{flood_path} が見つかりません。先に flood_shunan.py を実行してください")
    data["flood"] = gpd.read_file(flood_path)

    # 関連データセット
    prefix = "35215_shunan-shi_city_2024_"
    for key in ["shelter", "park", "station", "railway", "emergency_route", "border"]:
        path = DATA_DIR / f"{prefix}{key}.geojson"
        if path.exists():
            data[key] = gpd.read_file(path)

    return data


def calc_nearest_shelter_distance(
    buildings: gpd.GeoDataFrame,
    shelters: gpd.GeoDataFrame,
) -> pd.Series:
    """各建物から最寄り避難施設までの距離(m)を計算"""
    # メートル系に変換（JGD2011 平面直角座標系 第3系＝山口県）
    bldg_proj = buildings.to_crs(epsg=2445)
    shelter_proj = shelters.to_crs(epsg=2445)

    from shapely import unary_union

    shelter_points = unary_union(shelter_proj.geometry)

    distances = []
    for geom in bldg_proj.geometry:
        centroid = geom.centroid
        _, nearest = nearest_points(centroid, shelter_points)
        distances.append(centroid.distance(nearest))

    return pd.Series(distances, index=buildings.index)


def analyze(data: dict[str, gpd.GeoDataFrame]):
    """防災分析"""
    buildings = data["buildings"]
    flood = data["flood"]
    shelters = data.get("shelter")
    emergency = data.get("emergency_route")

    print("\n" + "=" * 60)
    print("防災アクセシビリティ分析")
    print("=" * 60)

    # --- 1. 建物×洪水 ---
    affected = gpd.sjoin(buildings, flood, how="inner", predicate="intersects")
    affected_ids = set(affected["gml_id"].unique())
    print(f"\n[建物×洪水]")
    print(f"  総建物数: {len(buildings)}棟")
    print(f"  浸水区域内: {len(affected_ids)}棟 ({len(affected_ids)/len(buildings)*100:.1f}%)")

    # --- 2. 避難施設の分析 ---
    if shelters is not None:
        print(f"\n[避難施設]")
        print(f"  総避難施設数: {len(shelters)}施設")

        # 洪水対応の避難施設
        flood_shelters = shelters[
            shelters["対象とする災害の分類"].str.contains("洪水", na=False)
        ]
        print(f"  洪水対応施設: {len(flood_shelters)}施設")

        # 避難施設が浸水区域内にあるか
        shelter_in_flood = gpd.sjoin(shelters, flood, how="inner", predicate="within")
        shelter_in_flood_ids = shelter_in_flood.index.unique()
        print(f"  浸水区域内の避難施設: {len(shelter_in_flood_ids)}施設 ← 要注意!")

        if len(shelter_in_flood_ids) > 0:
            for idx in shelter_in_flood_ids:
                row = shelters.loc[idx]
                rank = shelter_in_flood.loc[idx, "rank"]
                if isinstance(rank, pd.Series):
                    rank = rank.max()
                label = RANK_LABELS.get(int(rank), "不明") if pd.notna(rank) else "不明"
                print(f"    - {row['名称']} ({row['住所']}) → 浸水深{label}")

        # 建物→最寄り避難施設の距離
        print(f"\n[避難距離分析]")
        distances = calc_nearest_shelter_distance(buildings, flood_shelters)
        buildings["shelter_distance"] = distances

        print(f"  最寄り避難施設までの距離:")
        print(f"    平均: {distances.mean():.0f}m")
        print(f"    中央値: {distances.median():.0f}m")
        print(f"    最大: {distances.max():.0f}m")
        print(f"    500m以内: {(distances <= 500).sum()}棟 ({(distances <= 500).mean()*100:.1f}%)")
        print(f"    1km以内: {(distances <= 1000).sum()}棟 ({(distances <= 1000).mean()*100:.1f}%)")
        print(f"    1km超: {(distances > 1000).sum()}棟 ({(distances > 1000).mean()*100:.1f}%)")

        # 浸水区域内の建物の避難距離
        affected_distances = distances[buildings["gml_id"].isin(affected_ids)]
        if len(affected_distances) > 0:
            print(f"\n  浸水区域内の建物の避難距離:")
            print(f"    平均: {affected_distances.mean():.0f}m")
            print(f"    1km超: {(affected_distances > 1000).sum()}棟 ← 高リスク")

    # --- 3. 緊急輸送道路×洪水 ---
    if emergency is not None:
        print(f"\n[緊急輸送道路×洪水]")
        print(f"  総緊急輸送道路: {len(emergency)}区間")
        road_in_flood = gpd.sjoin(emergency, flood, how="inner", predicate="intersects")
        road_ids = road_in_flood.index.unique()
        print(f"  浸水区域と交差する道路: {len(road_ids)}区間")
        if len(road_ids) > 0:
            for idx in road_ids[:5]:
                row = emergency.loc[idx]
                print(f"    - {row['路線名称']} ({row['区分']})")

    return buildings, affected_ids


def visualize(data: dict, buildings: gpd.GeoDataFrame, affected_ids: set):
    """防災マップを生成"""
    OUTPUT_DIR.mkdir(exist_ok=True)
    flood = data["flood"]
    shelters = data.get("shelter")
    emergency = data.get("emergency_route")

    # --- matplotlib: 統計グラフ ---
    if "shelter_distance" in buildings.columns:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))

        # 避難距離ヒストグラム
        dist = buildings["shelter_distance"]
        axes[0].hist(dist, bins=30, color="steelblue", edgecolor="white")
        axes[0].axvline(x=500, color="green", linestyle="--", label="500m")
        axes[0].axvline(x=1000, color="orange", linestyle="--", label="1km")
        axes[0].set_xlabel("最寄り避難施設までの距離 (m)")
        axes[0].set_ylabel("建物棟数")
        axes[0].set_title("避難距離の分布")
        axes[0].legend()

        # 浸水×避難距離のクロス分析
        is_flood = buildings["gml_id"].isin(affected_ids)
        categories = []
        for _, row in buildings.iterrows():
            in_flood = row["gml_id"] in affected_ids
            far = row["shelter_distance"] > 1000
            if in_flood and far:
                categories.append("浸水+遠い(高リスク)")
            elif in_flood:
                categories.append("浸水のみ")
            elif far:
                categories.append("遠いのみ")
            else:
                categories.append("低リスク")

        cat_counts = pd.Series(categories).value_counts()
        colors_map = {
            "浸水+遠い(高リスク)": "#bd0026",
            "浸水のみ": "#fd8d3c",
            "遠いのみ": "#6baed6",
            "低リスク": "#4daf4a",
        }
        order = ["低リスク", "遠いのみ", "浸水のみ", "浸水+遠い(高リスク)"]
        cat_ordered = cat_counts.reindex(order).dropna()
        bar_colors = [colors_map[c] for c in cat_ordered.index]
        axes[1].barh(cat_ordered.index, cat_ordered.values, color=bar_colors)
        axes[1].set_xlabel("建物棟数")
        axes[1].set_title("リスクカテゴリ別の建物数")

        fig.suptitle("周南市 防災アクセシビリティ分析", fontsize=14)
        fig.tight_layout()
        path = OUTPUT_DIR / "shunan_disaster_stats.png"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        print(f"\n保存: {path}")
        plt.close()

    # --- folium: 防災マップ ---
    center_lat = buildings.geometry.centroid.y.mean()
    center_lng = buildings.geometry.centroid.x.mean()
    m = folium.Map(location=[center_lat, center_lng], zoom_start=14)

    folium.TileLayer(
        tiles="https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png",
        attr='<a href="https://maps.gsi.go.jp/">国土地理院</a>',
        name="国土地理院（淡色）",
    ).add_to(m)

    # 浸水区域
    flood_fg = folium.FeatureGroup(name="洪水浸水想定区域", show=True)
    for _, row in flood.iterrows():
        rank = int(row["rank"]) if pd.notna(row.get("rank")) else 0
        color = RANK_COLORS.get(rank, "#999")
        folium.GeoJson(
            row.geometry.__geo_interface__,
            style_function=lambda _f, c=color: {
                "fillColor": c, "color": c, "weight": 1, "fillOpacity": 0.35,
            },
            tooltip=f"{row.get('river', '')} {RANK_LABELS.get(rank, '')}",
        ).add_to(flood_fg)
    flood_fg.add_to(m)

    # 緊急輸送道路
    if emergency is not None:
        road_fg = folium.FeatureGroup(name="緊急輸送道路", show=True)
        for _, row in emergency.iterrows():
            folium.GeoJson(
                row.geometry.__geo_interface__,
                style_function=lambda _f: {
                    "color": "#2166ac", "weight": 3, "opacity": 0.8,
                },
                tooltip=f"{row['路線名称']} ({row['区分']})",
            ).add_to(road_fg)
        road_fg.add_to(m)

    # 建物（リスクカテゴリで色分け）
    bldg_fg = folium.FeatureGroup(name="建物（リスク色分け）", show=True)
    for _, row in buildings.iterrows():
        in_flood = row["gml_id"] in affected_ids
        far = row.get("shelter_distance", 0) > 1000 if pd.notna(row.get("shelter_distance")) else False

        if in_flood and far:
            color, label = "#bd0026", "高リスク（浸水+避難施設遠い）"
        elif in_flood:
            color, label = "#fd8d3c", "浸水区域内"
        elif far:
            color, label = "#6baed6", "避難施設1km超"
        else:
            color, label = "#999999", "低リスク"

        dist_text = f"<br>避難距離: {row['shelter_distance']:.0f}m" if pd.notna(row.get("shelter_distance")) else ""
        height_text = f"<br>高さ: {row['measured_height']}m" if pd.notna(row.get("measured_height")) else ""
        addr_text = f"<br>{row['address']}" if row.get("address") else ""

        folium.GeoJson(
            row.geometry.__geo_interface__,
            style_function=lambda _f, c=color: {
                "fillColor": c, "color": "#333", "weight": 0.3, "fillOpacity": 0.7,
            },
            tooltip=f"{label}{dist_text}{height_text}{addr_text}",
        ).add_to(bldg_fg)
    bldg_fg.add_to(m)

    # 避難施設
    if shelters is not None:
        shelter_fg = folium.FeatureGroup(name="避難施設", show=True)
        shelter_in_flood = set(
            gpd.sjoin(shelters, flood, how="inner", predicate="within").index.unique()
        )
        for idx, row in shelters.iterrows():
            in_flood = idx in shelter_in_flood
            icon_color = "red" if in_flood else "green"
            prefix = "⚠ 浸水区域内! " if in_flood else ""
            capacity = f"<br>収容: {int(row['収容人数'])}人" if pd.notna(row.get("収容人数")) else ""

            folium.Marker(
                location=[row.geometry.y, row.geometry.x],
                popup=f"<b>{row['名称']}</b><br>{row['住所']}{capacity}<br>{row['対象とする災害の分類']}",
                tooltip=f"{prefix}{row['名称']}",
                icon=folium.Icon(color=icon_color, icon="home", prefix="fa"),
            ).add_to(shelter_fg)
        shelter_fg.add_to(m)

    # 凡例
    legend_html = """
    <div style="position:fixed; bottom:30px; left:30px; z-index:1000;
                background:white; padding:10px; border-radius:5px;
                border:2px solid grey; font-size:12px; line-height:1.8;">
        <b>建物リスク</b><br>
        <span style="background:#bd0026;padding:2px 8px;color:white;">■</span> 浸水+避難施設遠い<br>
        <span style="background:#fd8d3c;padding:2px 8px;">■</span> 浸水区域内<br>
        <span style="background:#6baed6;padding:2px 8px;">■</span> 避難施設1km超<br>
        <span style="background:#999;padding:2px 8px;color:white;">■</span> 低リスク<br>
        <hr style="margin:4px 0;">
        <b>避難施設</b><br>
        🟢 安全圏 / 🔴 浸水区域内<br>
        <hr style="margin:4px 0;">
        <span style="color:#2166ac;">━━</span> 緊急輸送道路<br>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
    folium.LayerControl().add_to(m)

    path = OUTPUT_DIR / "shunan_disaster_map.html"
    m.save(str(path))
    print(f"保存: {path}")


def main():
    print("=" * 60)
    print("周南市 防災アクセシビリティ分析")
    print("=" * 60)

    print("\n[1/3] データ読み込み...")
    data = load_data()
    for key, gdf in data.items():
        print(f"  {key}: {len(gdf)}件")

    print("\n[2/3] 分析...")
    buildings, affected_ids = analyze(data)

    print("\n[3/3] 可視化...")
    visualize(data, buildings, affected_ids)

    print("\n" + "=" * 60)
    print("完了!")
    print("=" * 60)
    print("""
output/ に以下のファイルが生成されました:
  - shunan_disaster_map.html   : 防災アクセシビリティ地図
  - shunan_disaster_stats.png  : リスク統計グラフ

地図の見方:
  - 建物の色 → リスクカテゴリ（赤=浸水+避難困難、オレンジ=浸水、青=避難施設遠い）
  - 緑マーカー → 安全な避難施設 / 赤マーカー → 浸水区域内の避難施設
  - 青線 → 緊急輸送道路
  - 背景の色付き区域 → 洪水浸水想定区域（色が濃いほど浸水深が深い）
""")


if __name__ == "__main__":
    main()
