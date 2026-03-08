# ハンズオンログ #1: 環境構築〜建物データ分析〜インタラクティブ地図

実施日: 2026-03-08

## やったこと

### 1. 環境構築

```bash
uv init --python 3.12
uv add requests geopandas shapely matplotlib folium lxml
uv sync
```

devグループ: `pytest`, `ruff`, `ipython`, `jupyter`

### 2. PLATEAU API 動作確認

認証不要。3つのAPIを確認した。

#### REST（データカタログ）

```python
response = requests.get("https://api.plateauview.mlit.go.jp/datacatalog/plateau-datasets")
datasets = response.json()["datasets"]  # ← "datasets"キーの中にリスト
```

- 2026年3月時点で **6,695件** のデータセット
- 45都道府県カバー
- 最多はfld（洪水）2,226件、次にurf（都市計画）1,713件、bldg（建物）952件

#### CityGML ファイル検索

```python
response = requests.get(
    "https://api.plateauview.mlit.go.jp/datacatalog/citygml/m:533946",
    params={"types": "bldg"}
)
data = response.json()  # {"cities": [{cityName, cityCode, files: {bldg: [...]}}]}
```

- メッシュコード指定でCityGMLファイルURLを取得
- レスポンスは `cities` 配列で市区町村ごとに分かれる

#### GraphQL

```python
query = """
query($areaCodes: [AreaCode!], $includeTypes: [String!]) {
  datasets(input: {areaCodes: $areaCodes, includeTypes: $includeTypes}) {
    id name
    ... on PlateauDataset {
      year
      city { name code }
      type { code name }
      items { id name url format lod }
    }
  }
}
"""
variables = {"areaCodes": ["13101"], "includeTypes": ["bldg"]}
```

- `areaCodes`（複数形）に注意
- Relay形式ではなく直接リスト返却

### 3. 周南市のデータ確認

- 市区町村コード: **35215**
- 1次メッシュ: **5131**（緯度34.05, 経度131.8から計算）
- 中心部2次メッシュ: **513106**（70ファイル）
- 全域: 1次メッシュ5131で237ファイル
- データ年度: 2024年、仕様: 4.1

**整備範囲（indexmap参照）:**

| 項目 | 範囲 |
|------|------|
| LOD1（建物） | 205km² |
| LOD2（詳細3D） | 0.47km²（徳山駅〜港の狭い範囲のみ） |
| LOD1（都市設備・植生） | 0.05km² |

**データ種別（46件）:**
建物(bldg), 道路(tran), 広場(squr), 土地利用(luse), 洪水(fld)×16河川, 津波(tnm), 高潮(htd), 土砂災害(lsld), 都市計画(urf)×17, 都市設備(frn), 植生(veg)

### 4. CityGML パース

CityGML（XML）の建物要素から以下の属性を抽出できることを確認:

```
基本属性（bldg名前空間）:
  class, usage, measuredHeight, storeysAboveGround, storeysBelowGround, yearOfConstruction

詳細属性（uro:BuildingDetailAttribute）:
  totalFloorArea, buildingFootprintArea, buildingStructureType,
  landUseType, buildingHeight, surveyYear

ID属性（uro:BuildingIDAttribute）:
  buildingID, prefecture, city

住所（xAL:LocalityName）:
  例: "山口県周南市大字上村"

座標（gml:posList）:
  (緯度, 経度, 高さ) の繰り返し → Shapely変換時に (経度, 緯度) に入れ替え
```

### 5. 建物データ分析（10メッシュ分）

`analyze_shunan.py` で周南市中心部の10メッシュを分析:

**統計結果:**
- 大部分が3〜8mの低層建物（典型的な地方都市パターン）
- 最頻値: 約3m（平屋）で350棟以上
- 6〜8m（2〜3階建て）にも大きな山
- 20m超の建物はごくわずか（工場・倉庫が中心）

**出力ファイル:**
- `output/shunan_buildings.geojson` (1.2MB) — 建物座標＋属性
- `output/shunan_buildings_height.png` — フットプリント地図（高さ色分け）
- `output/shunan_height_distribution.png` — 高さ分布ヒストグラム

### 6. folium インタラクティブ地図

`map_shunan.py` でHTMLインタラクティブ地図を生成:

- 建物クリックでポップアップ（高さ・階数・住所・延床面積）
- タイルレイヤー切り替え（OpenStreetMap / 国土地理院淡色 / 航空写真）
- 高さで色分け + 凡例表示
- GeoJSONはHTMLにインラインで埋め込み（オフラインでは背景地図のみ非表示）

**出力:** `output/shunan_map.html` (1.4MB)

## ハマったポイント

1. **メッシュコードの間違い**: 最初 `513140` で404エラー。緯度経度から正しく計算して `5131` / `513106` を特定
2. **GraphQLスキーマの差異**: `areaCode`（単数形）ではなく `areaCodes`（複数形）。`plateauSpec` ではなく `plateauSpecMinor`。イントロスペクションで確認して解決
3. **matplotlib日本語文字化け**: `plt.rcParams["font.family"] = "Hiragino Sans"` で解決（macOS）
4. **REST APIレスポンス形式**: ドキュメントの予測と実際が異なる。`{"datasets": [...]}` や `{"cities": [...]}` のラッパーキーがある

### 7. 洪水浸水想定区域分析

`flood_shunan.py` で8河川のL2（想定最大規模）洪水データをパース:

**洪水CityGMLの構造:**
- 要素: `wtr:WaterBody`（建物の`bldg:Building`とは異なる）
- 属性: `uro:RiverFloodingRiskAttribute` 内に `rank`（浸水深ランク）
- ランク仕様: 1=0.5m未満, 2=0.5-3m, 3=3-5m, 4=5-10m, 5=10-20m, 6=20m超
- `description`: 1=計画規模, 2=想定最大規模
- ファイルパスで河川名と規模を判別: `fld/pref/{河川名}/{メッシュ}_fld_6697_l{規模}_op.gml`

**8河川（周南市）:**
錦川, 渋川, 島地川, 西光寺川, 島田川, 末武川, 富田川, 夜市川

**分析結果（10メッシュ分）:**
- 浸水区域内の建物: 25棟/1,479棟（1.7%）
- ランク1（0.5m未満）15棟、ランク2・3が各5棟

### 8. 防災アクセシビリティ分析

`disaster_shunan.py` でCKAN関連データセットと組み合わせた複合分析:

**CKANの関連データセット（GeoJSON）:**
```
data/35215_shunan-shi_city_2024_shelter.geojson    - 避難施設（185件、Point）
data/35215_shunan-shi_city_2024_park.geojson       - 公園（104件、Point）
data/35215_shunan-shi_city_2024_landmark.geojson   - ランドマーク（169件、Point）
data/35215_shunan-shi_city_2024_station.geojson    - 駅（10件、Point）
data/35215_shunan-shi_city_2024_railway.geojson    - 鉄道（28件、LineString）
data/35215_shunan-shi_city_2024_emergency_route.geojson - 緊急輸送道路（47件、LineString）
data/35215_shunan-shi_city_2024_border.geojson     - 市境界（1件、MultiPolygon）
```

ダウンロード元: https://www.geospatial.jp/ckan/dataset/plateau-35215-shunan-shi-2024

**避難施設の属性:** 名称, 住所, 収容人数, 対象とする災害の分類, 施設の種類, 高さ

**分析手法:**
- `shapely.ops.nearest_points` で各建物から最寄り洪水対応避難施設までの距離を計算
- EPSG:2445（JGD2011 平面直角第3系=山口県）に投影してメートル単位で距離計算
- `gpd.sjoin` で避難施設自体が浸水区域内にあるか判定

**分析結果:**
- 避難距離の分布が二峰性（300m付近と1,000〜1,500m付近にピーク）
- 半数以上の建物が最寄り避難施設まで1km超
- リスクカテゴリ: 低リスク≈550棟, 遠いのみ≈850棟, 浸水のみ≈60棟, 高リスク≈30棟

### 9. pydeck 3Dビュー

`view3d_shunan.py` で建物の3D表示:

- **pydeck**: deck.gl のPythonラッパー。`GeoJsonLayer` の `extruded=True` で建物押し出し
- **base map**: `map_provider="carto"`, `map_style="dark"` で無料タイル使用（Mapboxはキー不要のcartoに変更）
- **色分け**: `height_to_color()` 関数で高さに応じたグラデーション
- **操作**: 右ドラッグで回転、スクロールでズーム、ホバーで属性表示

**出力:** `output/shunan_3d.html`

### 10. フル3Dビュー（5レイヤー重ね）

`view3d_full_shunan.py` で複数データ種別を重畳表示:

**API経由で追加取得したデータ:**
- 土地利用 (`luse`): 21,201区画。19種の用途コード（201=田, 222=住宅用地 等）で色分け
- 植生 (`veg`): 434件。`ColumnLayer` で緑の柱として表示（高さ×5倍）
- 都市設備 (`frn`): 423件。`ScatterplotLayer` で黄色い点として表示

**レイヤー構成:**
1. 地面 = 土地利用（GeoJsonLayer, extruded=False）
2. 建物3D = 用途色分け（GeoJsonLayer, extruded=True）
3. 植生 = 緑の柱（ColumnLayer）
4. 都市設備 = 黄色い点（ScatterplotLayer）
5. 洪水 = 半透明3D（GeoJsonLayer, 浸水深で高さ変化）

**出力:** `output/shunan_3d_full.html`

### 11. TouchDesigner エクスポート

`export_td_shunan.py` で全データをTD用フォーマットに変換:

**座標変換:**
- EPSG:4326（経緯度）→ EPSG:2445（JGD2011 平面直角第3系、山口県）
- データ中心を原点(0,0,0)にオフセット → ローカルメートル座標
- OBJ座標: X=東西, Y=高さ, Z=南北

**出力ファイル:**
| ファイル | 形式 | 内容 | TD読み込み |
|---------|------|------|-----------|
| buildings.obj | OBJ | 建物押し出しメッシュ 1,479棟 (1.1MB) | File In SOP |
| landuse.obj | OBJ | 土地利用フラットメッシュ 21,201区画 (21.5MB) | File In SOP |
| flood.obj | OBJ | 洪水区域メッシュ 4,348区域 | File In SOP |
| shelters.csv | CSV | 避難施設 185件 (P(0),P(1),P(2)) | Table DAT → DAT to SOP |
| vegetation.csv | CSV | 植生 434件 | Table DAT → DAT to SOP |
| furniture.csv | CSV | 都市設備 423件 | Table DAT → DAT to SOP |
| stations.csv | CSV | 駅 10件 | Table DAT → DAT to SOP |
| *_attr.csv | CSV | 属性データ | Table DAT → Script参照 |

**TD側の読み込み手順:**
1. File In SOP → OBJファイル指定 → 3Dメッシュ表示
2. Table DAT → CSVファイル指定 → DAT to SOP（Point Type）→ Instancer/Particle で可視化
3. 属性CSVは CHOP Execute や Script DAT で参照

## ハマったポイント（追加）

5. **CityGMLの洪水データ**: 建物（`bldg:Building`）と構造が異なり `wtr:WaterBody` を使う。属性も `uro:RiverFloodingRiskAttribute` と独自
6. **座標系変換**: 距離計算にはEPSG:4326（経緯度）からEPSG:2445（平面直角）への変換が必要
7. **CKANデータ**: CityGML APIには含まれないGeoJSON（避難施設等）はCKANから別途ダウンロード

## 次にやりたいこと

- [ ] 全70メッシュに拡大して周南市全体を地図化
- [x] 洪水浸水想定区域と建物の重ね合わせ（防災分析）
- [x] CKANデータセットとの組み合わせ（避難施設・緊急輸送道路）
- [x] pydeck 3Dビュー（建物＋洪水＋土地利用＋植生＋都市設備）
- [x] TouchDesigner用エクスポート（OBJ＋CSV、ローカルメートル座標）
- [ ] データのモジュール化（共通関数をライブラリに切り出し）
- [ ] 津波・高潮・土砂災害データとの統合分析
- [ ] 全域分析による避難施設カバレッジの評価
- [ ] TouchDesignerでリアルタイム可視化の作り込み
