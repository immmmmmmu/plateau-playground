"""
周南市の建物データをfoliumでインタラクティブ地図に表示

使い方:
  uv run python map_shunan.py

出力:
  output/shunan_map.html をブラウザで開く
"""

from pathlib import Path

import folium
import geopandas as gpd

OUTPUT_DIR = Path("output")
GEOJSON_PATH = OUTPUT_DIR / "shunan_buildings.geojson"


def height_to_color(height: float | None) -> str:
    """建物高さに応じた色を返す"""
    if height is None or height != height:  # NaN check
        return "#cccccc"
    if height >= 20:
        return "#b10026"
    if height >= 15:
        return "#e31a1c"
    if height >= 10:
        return "#fc4e2a"
    if height >= 7:
        return "#fd8d3c"
    if height >= 5:
        return "#feb24c"
    if height >= 3:
        return "#fed976"
    return "#ffffb2"


def make_popup(feature: dict) -> str:
    """建物のポップアップHTMLを生成"""
    props = feature["properties"]
    lines = []

    if props.get("building_id"):
        lines.append(f"<b>ID:</b> {props['building_id']}")
    if props.get("address"):
        lines.append(f"<b>住所:</b> {props['address']}")
    if props.get("measured_height"):
        lines.append(f"<b>高さ:</b> {props['measured_height']}m")
    if props.get("storeys_above"):
        lines.append(f"<b>階数:</b> {int(props['storeys_above'])}階")
    if props.get("total_floor_area"):
        lines.append(f"<b>延床面積:</b> {props['total_floor_area']}m²")
    if props.get("footprint_area"):
        lines.append(f"<b>建築面積:</b> {props['footprint_area']}m²")
    if props.get("usage"):
        lines.append(f"<b>用途コード:</b> {props['usage']}")
    if props.get("structure_type"):
        lines.append(f"<b>構造コード:</b> {props['structure_type']}")

    return "<br>".join(lines) if lines else "（属性なし）"


def main():
    print("GeoJSON読み込み中...")
    if not GEOJSON_PATH.exists():
        print(f"エラー: {GEOJSON_PATH} が見つかりません")
        print("先に analyze_shunan.py を実行してください")
        return

    gdf = gpd.read_file(GEOJSON_PATH)
    print(f"建物数: {len(gdf)}棟")

    # 地図の中心を計算
    center_lat = gdf.geometry.centroid.y.mean()
    center_lng = gdf.geometry.centroid.x.mean()

    print("地図を生成中...")
    m = folium.Map(
        location=[center_lat, center_lng],
        zoom_start=14,
        tiles="OpenStreetMap",
    )

    # 国土地理院タイルも追加（切り替え可能に）
    folium.TileLayer(
        tiles="https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png",
        attr='<a href="https://maps.gsi.go.jp/development/ichiran.html">国土地理院</a>',
        name="国土地理院（淡色）",
    ).add_to(m)

    folium.TileLayer(
        tiles="https://cyberjapandata.gsi.go.jp/xyz/seamlessphoto/{z}/{x}/{y}.jpg",
        attr='<a href="https://maps.gsi.go.jp/development/ichiran.html">国土地理院</a>',
        name="国土地理院（航空写真）",
    ).add_to(m)

    # 建物をGeoJSONレイヤーとして追加
    folium.GeoJson(
        gdf.__geo_interface__,
        name="建物",
        style_function=lambda feature: {
            "fillColor": height_to_color(feature["properties"].get("measured_height")),
            "color": "#333333",
            "weight": 0.5,
            "fillOpacity": 0.7,
        },
        popup=folium.GeoJsonPopup(
            fields=["building_id", "address", "measured_height", "storeys_above", "total_floor_area"],
            aliases=["建物ID", "住所", "高さ(m)", "階数", "延床面積(m²)"],
            localize=True,
        ),
        tooltip=folium.GeoJsonTooltip(
            fields=["measured_height", "storeys_above", "address"],
            aliases=["高さ", "階数", "住所"],
        ),
    ).add_to(m)

    # 凡例を追加
    legend_html = """
    <div style="position:fixed; bottom:30px; left:30px; z-index:1000;
                background:white; padding:10px; border-radius:5px;
                border:2px solid grey; font-size:13px;">
        <b>建物高さ</b><br>
        <span style="background:#b10026;padding:2px 10px;color:white;">20m+</span><br>
        <span style="background:#fc4e2a;padding:2px 10px;color:white;">10-20m</span><br>
        <span style="background:#fd8d3c;padding:2px 10px;">7-10m</span><br>
        <span style="background:#feb24c;padding:2px 10px;">5-7m</span><br>
        <span style="background:#fed976;padding:2px 10px;">3-5m</span><br>
        <span style="background:#ffffb2;padding:2px 10px;">&lt;3m</span><br>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # レイヤーコントロール
    folium.LayerControl().add_to(m)

    # 保存
    OUTPUT_DIR.mkdir(exist_ok=True)
    output_path = OUTPUT_DIR / "shunan_map.html"
    m.save(str(output_path))
    print(f"\n保存: {output_path}")
    print("ブラウザで開いてください: open output/shunan_map.html")


if __name__ == "__main__":
    main()
