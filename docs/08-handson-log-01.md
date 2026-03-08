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

## 次にやりたいこと

- [ ] 全70メッシュに拡大して周南市全体を地図化
- [ ] 洪水浸水想定区域と建物の重ね合わせ（防災分析）
- [ ] データのモジュール化（共通関数をライブラリに切り出し）
