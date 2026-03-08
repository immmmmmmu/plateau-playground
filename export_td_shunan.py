"""
周南市データ → TouchDesigner エクスポート

建物・土地利用・洪水・避難施設・植生・都市設備をTD用に変換:
  - OBJ: 3Dメッシュ（File In SOP で読み込み）
  - CSV: ポイントデータ（Table DAT → DAT to SOP）
  - 座標系: EPSG:2445（JGD2011 平面直角第3系）のローカルメートル座標

使い方:
  uv run python export_td_shunan.py

出力:
  output/touchdesigner/
    buildings.obj          - 建物3Dメッシュ
    buildings_attr.csv     - 建物属性（高さ・用途・住所）
    landuse.obj            - 土地利用フラットメッシュ
    landuse_attr.csv       - 土地利用属性（分類・色）
    flood.obj              - 洪水浸水区域メッシュ
    flood_attr.csv         - 洪水属性（ランク・浸水深）
    shelters.csv           - 避難施設ポイント
    vegetation.csv         - 植生ポイント
    furniture.csv          - 都市設備ポイント
    stations.csv           - 駅ポイント
    origin.txt             - 原点座標（EPSG:2445の値）
"""

import csv
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon

OUTPUT_DIR = Path("output")
TD_DIR = OUTPUT_DIR / "touchdesigner"

# EPSG:2445 = JGD2011 平面直角座標系 第3系（山口県）
CRS_METER = "EPSG:2445"


def to_local_meters(gdf: gpd.GeoDataFrame, origin_x: float, origin_y: float) -> gpd.GeoDataFrame:
    """EPSG:4326 → EPSG:2445 → 原点オフセット適用"""
    projected = gdf.to_crs(CRS_METER)
    projected["geometry"] = projected["geometry"].translate(xoff=-origin_x, yoff=-origin_y)
    return projected


def compute_origin(gdf: gpd.GeoDataFrame) -> tuple[float, float]:
    """データ中心のEPSG:2445座標を返す"""
    projected = gdf.to_crs(CRS_METER)
    bounds = projected.total_bounds  # minx, miny, maxx, maxy
    cx = (bounds[0] + bounds[2]) / 2
    cy = (bounds[1] + bounds[3]) / 2
    return cx, cy


def polygon_to_triangles(coords: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """ポリゴン座標をファン三角形分割（凸近似）"""
    n = len(coords)
    if coords[-1] == coords[0]:
        n -= 1
    triangles = []
    for i in range(1, n - 1):
        triangles.append((0, i, i + 1))
    return triangles


def export_buildings_obj(
    gdf: gpd.GeoDataFrame, origin_x: float, origin_y: float, path: Path, attr_path: Path
):
    """建物を押し出しOBJとしてエクスポート"""
    projected = to_local_meters(gdf, origin_x, origin_y)

    vertices = []
    faces = []
    attrs = []
    vertex_offset = 0

    for idx, row in projected.iterrows():
        geom = row.geometry
        height = float(row.get("measured_height") or 3.0)

        # MultiPolygon → 最大のPolygonだけ使う
        if geom.geom_type == "MultiPolygon":
            geom = max(geom.geoms, key=lambda g: g.area)
        if geom.geom_type != "Polygon":
            continue

        coords = list(geom.exterior.coords)
        if len(coords) < 4:
            continue
        # 閉じたリングなので最後を除去
        if coords[-1] == coords[0]:
            coords = coords[:-1]
        n = len(coords)
        if n < 3:
            continue

        # 底面頂点 (z=0)
        for x, y in coords:
            vertices.append((x, 0.0, y))  # OBJ: x=東西, y=上, z=南北
        # 上面頂点 (z=height)
        for x, y in coords:
            vertices.append((x, height, y))

        base = vertex_offset + 1  # OBJは1-indexed

        # 底面（反転）
        for i in range(1, n - 1):
            faces.append((base, base + i + 1, base + i))

        # 上面
        top_base = base + n
        for i in range(1, n - 1):
            faces.append((top_base, top_base + i, top_base + i + 1))

        # 側面
        for i in range(n):
            j = (i + 1) % n
            b0 = base + i
            b1 = base + j
            t0 = base + n + i
            t1 = base + n + j
            faces.append((b0, b1, t1))
            faces.append((b0, t1, t0))

        vertex_offset += n * 2

        attrs.append({
            "id": idx,
            "height": height,
            "usage": row.get("usage") or "",
            "storeys": row.get("storeys_above") or "",
            "address": row.get("address") or "",
            "floor_area": row.get("total_floor_area") or "",
        })

    # OBJ書き出し
    with open(path, "w") as f:
        f.write(f"# Shunan buildings: {len(attrs)} objects\n")
        for v in vertices:
            f.write(f"v {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
        for face in faces:
            f.write(f"f {face[0]} {face[1]} {face[2]}\n")

    # 属性CSV
    with open(attr_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "height", "usage", "storeys", "address", "floor_area"])
        writer.writeheader()
        writer.writerows(attrs)

    return len(attrs)


def export_polygon_obj(
    gdf: gpd.GeoDataFrame, origin_x: float, origin_y: float,
    path: Path, attr_path: Path, height_col: str | None = None, attr_cols: list[str] | None = None,
):
    """ポリゴンデータをフラットOBJ（またはheight付き）としてエクスポート"""
    projected = to_local_meters(gdf, origin_x, origin_y)

    vertices = []
    faces = []
    attrs = []
    vertex_offset = 0

    for idx, row in projected.iterrows():
        geom = row.geometry
        h = float(row[height_col]) if height_col and row.get(height_col) else 0.0

        if geom.geom_type == "MultiPolygon":
            polys = list(geom.geoms)
        elif geom.geom_type == "Polygon":
            polys = [geom]
        else:
            continue

        for poly in polys:
            coords = list(poly.exterior.coords)
            if coords[-1] == coords[0]:
                coords = coords[:-1]
            n = len(coords)
            if n < 3:
                continue

            for x, y in coords:
                vertices.append((x, h, y))

            base = vertex_offset + 1
            for i in range(1, n - 1):
                faces.append((base, base + i, base + i + 1))
            vertex_offset += n

        attr_row = {"id": idx}
        if attr_cols:
            for col in attr_cols:
                attr_row[col] = row.get(col) or ""
        attrs.append(attr_row)

    with open(path, "w") as f:
        f.write(f"# Shunan polygons: {len(attrs)} features\n")
        for v in vertices:
            f.write(f"v {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
        for face in faces:
            f.write(f"f {face[0]} {face[1]} {face[2]}\n")

    fieldnames = ["id"] + (attr_cols or [])
    with open(attr_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(attrs)

    return len(attrs)


def export_points_csv(
    gdf: gpd.GeoDataFrame, origin_x: float, origin_y: float,
    path: Path, height_col: str | None = None, extra_cols: list[str] | None = None,
):
    """ポイントデータをTD用CSVとしてエクスポート（P(0), P(1), P(2) = x, y, z）"""
    projected = gdf.to_crs(CRS_METER)

    fieldnames = ["P(0)", "P(1)", "P(2)"]
    if extra_cols:
        fieldnames.extend(extra_cols)

    rows = []
    for _, row in projected.iterrows():
        pt = row.geometry
        if pt is None or pt.is_empty:
            continue
        x = pt.x - origin_x
        y = pt.y - origin_y
        h = float(row[height_col]) if height_col and row.get(height_col) else 0.0
        r = {"P(0)": f"{x:.4f}", "P(1)": f"{h:.4f}", "P(2)": f"{y:.4f}"}
        if extra_cols:
            for col in extra_cols:
                r[col] = row.get(col) or ""
        rows.append(r)

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def main():
    print("=" * 60)
    print("周南市 → TouchDesigner エクスポート")
    print("=" * 60)

    TD_DIR.mkdir(parents=True, exist_ok=True)

    # --- 建物（基準データ、原点計算に使用）---
    print("\n[1/6] 建物データ読み込み...")
    buildings = gpd.read_file(OUTPUT_DIR / "shunan_buildings.geojson")
    print(f"  建物: {len(buildings)}棟")

    # 原点計算（全データ共通）
    origin_x, origin_y = compute_origin(buildings)
    print(f"  原点 (EPSG:2445): x={origin_x:.2f}, y={origin_y:.2f}")

    # 原点情報保存
    with open(TD_DIR / "origin.txt", "w") as f:
        f.write(f"# 座標原点 (EPSG:2445 = JGD2011 平面直角第3系)\n")
        f.write(f"# TouchDesigner内の (0,0,0) に対応する実世界座標\n")
        f.write(f"origin_x={origin_x:.6f}\n")
        f.write(f"origin_y={origin_y:.6f}\n")
        f.write(f"crs=EPSG:2445\n")

    # 建物OBJ
    print("  OBJエクスポート中...")
    n = export_buildings_obj(
        buildings, origin_x, origin_y,
        TD_DIR / "buildings.obj", TD_DIR / "buildings_attr.csv",
    )
    obj_size = (TD_DIR / "buildings.obj").stat().st_size / 1024 / 1024
    print(f"  → buildings.obj ({n}棟, {obj_size:.1f}MB)")

    # --- 洪水 ---
    flood_path = OUTPUT_DIR / "shunan_flood.geojson"
    if flood_path.exists():
        print("\n[2/6] 洪水浸水区域...")
        flood = gpd.read_file(flood_path)
        # 浸水深マップ（rankからメートル値に変換）
        depth_map = {1: 0.5, 2: 2.0, 3: 4.0, 4: 7.0, 5: 15.0}
        flood["flood_height"] = flood["rank"].apply(lambda r: depth_map.get(int(r) if r else 1, 1.0))
        n = export_polygon_obj(
            flood, origin_x, origin_y,
            TD_DIR / "flood.obj", TD_DIR / "flood_attr.csv",
            height_col="flood_height",
            attr_cols=["rank", "flood_height"],
        )
        print(f"  → flood.obj ({n}区域)")
    else:
        print("\n[2/6] 洪水データなし（スキップ）")

    # --- 土地利用（APIから取得済みなら使う、なければスキップ）---
    # 土地利用は view3d_full_shunan.py の load_land_use() で取得するが
    # ここでは再取得せず、APIアクセスを省略可能にする
    print("\n[3/6] 土地利用データ...")
    try:
        from view3d_full_shunan import load_land_use
        luse = load_land_use()
        n = export_polygon_obj(
            luse, origin_x, origin_y,
            TD_DIR / "landuse.obj", TD_DIR / "landuse_attr.csv",
            attr_cols=["class", "name", "color"],
        )
        obj_size = (TD_DIR / "landuse.obj").stat().st_size / 1024 / 1024
        print(f"  → landuse.obj ({n}区画, {obj_size:.1f}MB)")
    except Exception as e:
        print(f"  スキップ: {e}")

    # --- 避難施設 ---
    print("\n[4/6] 避難施設...")
    shelter_path = Path("data/35215_shunan-shi_city_2024_shelter.geojson")
    if shelter_path.exists():
        shelters = gpd.read_file(shelter_path)
        n = export_points_csv(
            shelters, origin_x, origin_y,
            TD_DIR / "shelters.csv",
            extra_cols=["名称", "住所", "収容人数"],
        )
        print(f"  → shelters.csv ({n}件)")
    else:
        print("  データなし（スキップ）")

    # --- 植生・都市設備（APIから取得）---
    print("\n[5/6] 植生・都市設備...")
    try:
        from view3d_full_shunan import load_furniture, load_vegetation
        veg = load_vegetation()
        n = export_points_csv(
            veg, origin_x, origin_y,
            TD_DIR / "vegetation.csv",
            height_col="height",
        )
        print(f"  → vegetation.csv ({n}件)")

        frn = load_furniture()
        n = export_points_csv(
            frn, origin_x, origin_y,
            TD_DIR / "furniture.csv",
            extra_cols=["name"],
        )
        print(f"  → furniture.csv ({n}件)")
    except Exception as e:
        print(f"  スキップ: {e}")

    # --- 駅 ---
    print("\n[6/6] 駅...")
    station_path = Path("data/35215_shunan-shi_city_2024_station.geojson")
    if station_path.exists():
        stations = gpd.read_file(station_path)
        n = export_points_csv(
            stations, origin_x, origin_y,
            TD_DIR / "stations.csv",
            extra_cols=["名称"],
        )
        print(f"  → stations.csv ({n}件)")
    else:
        print("  データなし（スキップ）")

    # サマリー
    print("\n" + "=" * 60)
    print(f"出力先: {TD_DIR}/")
    print("=" * 60)

    files = sorted(TD_DIR.glob("*"))
    total_size = sum(f.stat().st_size for f in files)
    for f in files:
        size = f.stat().st_size
        if size > 1024 * 1024:
            print(f"  {f.name:30s} {size / 1024 / 1024:.1f} MB")
        else:
            print(f"  {f.name:30s} {size / 1024:.1f} KB")
    print(f"  {'合計':30s} {total_size / 1024 / 1024:.1f} MB")

    print("""
TouchDesigner での読み込み方法:

1. 建物3D (buildings.obj)
   File In SOP → file = buildings.obj
   → そのまま3Dメッシュとして表示

2. ポイントデータ (shelters.csv, vegetation.csv, etc.)
   Table DAT → file = shelters.csv
   → DAT to SOP → Point タイプ
   → Particle SOP や Instancer で可視化

3. 属性データ (buildings_attr.csv, etc.)
   Table DAT → file = buildings_attr.csv
   → CHOP Execute や Script DAT で参照

4. 座標系
   origin.txt に原点情報あり
   全データの中心が (0, 0, 0) になるよう変換済み
   Y軸=高さ、X軸=東西、Z軸=南北（メートル単位）
""")


if __name__ == "__main__":
    main()
