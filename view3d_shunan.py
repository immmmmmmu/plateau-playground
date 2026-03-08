"""
周南市の建物データを3D表示

使い方:
  uv run python view3d_shunan.py

出力:
  output/shunan_3d.html - ブラウザで3Dビュー（ドラッグで回転、スクロールでズーム）
"""

import json
from pathlib import Path

import geopandas as gpd
import pydeck as pdk

OUTPUT_DIR = Path("output")
BUILDINGS_PATH = OUTPUT_DIR / "shunan_buildings.geojson"
FLOOD_PATH = OUTPUT_DIR / "shunan_flood.geojson"


def height_to_color(height: float) -> list[int]:
    """高さに応じたRGBA色"""
    if height >= 20:
        return [177, 0, 38, 200]
    if height >= 15:
        return [227, 26, 28, 200]
    if height >= 10:
        return [252, 78, 42, 200]
    if height >= 7:
        return [253, 141, 60, 180]
    if height >= 5:
        return [254, 178, 76, 180]
    if height >= 3:
        return [254, 217, 118, 160]
    return [255, 255, 178, 140]


def main():
    print("データ読み込み中...")
    gdf = gpd.read_file(BUILDINGS_PATH)
    print(f"建物数: {len(gdf)}棟")

    # GeoJSONのfeatureリストを作成（pydeckに渡す）
    features = json.loads(gdf.to_json())

    # 各featureに色情報を追加
    for feature in features["features"]:
        h = feature["properties"].get("measured_height") or 3
        feature["properties"]["height"] = float(h)
        color = height_to_color(float(h))
        feature["properties"]["fill_color"] = color

    # 建物3Dレイヤー
    building_layer = pdk.Layer(
        "GeoJsonLayer",
        data=features,
        get_elevation="properties.height",
        elevation_scale=1,
        extruded=True,
        wireframe=True,
        get_fill_color="properties.fill_color",
        get_line_color=[80, 80, 80, 150],
        line_width_min_pixels=1,
        pickable=True,
        auto_highlight=True,
    )

    layers = [building_layer]

    # 洪水浸水区域があれば追加
    if FLOOD_PATH.exists():
        print("洪水データ読み込み中...")
        flood_gdf = gpd.read_file(FLOOD_PATH)
        flood_features = json.loads(flood_gdf.to_json())

        rank_colors = {
            1: [255, 255, 178, 100],
            2: [254, 204, 92, 120],
            3: [253, 141, 60, 140],
            4: [240, 59, 32, 160],
            5: [189, 0, 38, 180],
        }
        for feature in flood_features["features"]:
            rank = feature["properties"].get("rank")
            r = int(rank) if rank else 1
            feature["properties"]["flood_color"] = rank_colors.get(r, [150, 150, 150, 100])
            # 浸水深に応じた高さ（視覚効果）
            depth_map = {1: 0.5, 2: 2, 3: 4, 4: 7, 5: 15}
            feature["properties"]["flood_height"] = depth_map.get(r, 1)

        flood_layer = pdk.Layer(
            "GeoJsonLayer",
            data=flood_features,
            get_elevation="properties.flood_height",
            elevation_scale=1,
            extruded=True,
            wireframe=False,
            get_fill_color="properties.flood_color",
            pickable=True,
        )
        layers.append(flood_layer)
        print(f"洪水区域: {len(flood_gdf)}区域")

    # ビューの設定（周南市中心部を斜め上から見下ろす）
    center_lng = (gdf.geometry.bounds["minx"].min() + gdf.geometry.bounds["maxx"].max()) / 2
    center_lat = (gdf.geometry.bounds["miny"].min() + gdf.geometry.bounds["maxy"].max()) / 2

    view_state = pdk.ViewState(
        latitude=center_lat,
        longitude=center_lng,
        zoom=14,
        pitch=55,  # 見下ろし角度
        bearing=-20,  # 回転角度
    )

    # HTMLテンプレート（タイトルと操作説明を追加）
    tooltip = {
        "html": """
        <div style="font-family: sans-serif; padding: 4px;">
            <b>高さ:</b> {height}m<br/>
            <b>階数:</b> {storeys_above}<br/>
            <b>住所:</b> {address}<br/>
            <b>延床面積:</b> {total_floor_area}m²
        </div>
        """,
        "style": {"backgroundColor": "rgba(0,0,0,0.7)", "color": "white"},
    }

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        tooltip=tooltip,
        map_provider="carto",
        map_style="dark",  # "dark", "light", "road", "satellite" が選べる
    )

    OUTPUT_DIR.mkdir(exist_ok=True)
    output_path = OUTPUT_DIR / "shunan_3d.html"
    deck.to_html(str(output_path))
    print(f"\n保存: {output_path}")
    print("ブラウザで開いてください: open output/shunan_3d.html")
    print("\n操作方法:")
    print("  ドラッグ: 移動")
    print("  右ドラッグ / Ctrl+ドラッグ: 回転・傾き")
    print("  スクロール: ズーム")
    print("  建物クリック: 属性表示")


if __name__ == "__main__":
    main()
