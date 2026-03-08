# クイックスタート: PythonでPLATEAUデータを扱う

## 環境構築

```bash
cd /Users/imds/Dev/opendata-plateau

# uv でパッケージ管理（セットアップ済み）
uv sync

# 実行
uv run python main.py
```

## Step 1: API でデータカタログを確認

```python
import requests

# 全データセット一覧
url = "https://api.plateauview.mlit.go.jp/datacatalog/plateau-datasets"
response = requests.get(url)
datasets = response.json()["datasets"]  # "datasets" キーの中にリストがある

# データセット数を確認
print(f"データセット数: {len(datasets)}")

# 最初の5件を表示
for ds in datasets[:5]:
    print(f"  {ds['name']} - {ds['type_en']} (LOD{ds['lod']})")
```

レスポンス例:
```json
{
  "id": "26202_bldg_lod1",
  "name": "建築物モデル（舞鶴市）",
  "pref": "京都府",
  "city": "舞鶴市",
  "city_code": "26202",
  "type_en": "bldg",
  "url": "https://assets.cms.plateau.reearth.io/assets/.../tileset.json",
  "year": 2025,
  "format": "3D Tiles",
  "lod": "1",
  "texture": true
}
```

## Step 2: 特定エリアのCityGMLファイルを検索

```python
import requests

# 東京都千代田区周辺（2次メッシュコード 533946）の建物データ
mesh_code = "533946"
url = f"https://api.plateauview.mlit.go.jp/datacatalog/citygml/m:{mesh_code}"
params = {"types": "bldg"}

response = requests.get(url, params=params)
data = response.json()

# cities の中に市区町村ごとのファイルリストがある
for city in data["cities"]:
    files = city["files"]["bldg"]
    print(f"{city['cityName']} ({city['cityCode']}): {len(files)}ファイル")
    for f in files[:3]:
        print(f"  メッシュ {f['code']} (maxLOD: {f['maxLod']})")
        print(f"  URL: {f['url']}")
```

レスポンス構造:
```json
{
  "cities": [
    {
      "cityCode": "13101",
      "cityName": "千代田区",
      "year": 2023,
      "spec": "4.1",
      "files": {
        "bldg": [
          {
            "code": "53394600",
            "maxLod": 2,
            "url": "https://.../.../53394600_bldg_6697_op.gml"
          }
        ]
      }
    }
  ]
}
```

## Step 3: GraphQL で柔軟に検索

```python
import requests

url = "https://api.plateauview.mlit.go.jp/datacatalog/graphql"

# 千代田区（13101）の建物モデルを検索
query = """
query($areaCodes: [AreaCode!], $includeTypes: [String!]) {
  datasets(input: {areaCodes: $areaCodes, includeTypes: $includeTypes}) {
    id
    name
    ... on PlateauDataset {
      year
      city { name code }
      type { code name }
      items {
        id name url format lod
      }
    }
  }
}
"""

variables = {"areaCodes": ["13101"], "includeTypes": ["bldg"]}
response = requests.post(url, json={"query": query, "variables": variables})
data = response.json()

for ds in data["data"]["datasets"]:
    print(f"{ds['name']} ({ds.get('year', 'N/A')}年)")
    for item in ds.get("items", []):
        print(f"  {item['name']}: {item['format']} (LOD{item.get('lod', 'N/A')})")
```

レスポンス例:
```
建築物モデル（千代田区） (2023年)
  LOD1: CESIUM3DTILES (LOD1)
  LOD2: CESIUM3DTILES (LOD2)
  LOD2（テクスチャなし）: CESIUM3DTILES (LOD2)
```

## Step 4: CityGML属性を取得

```python
import requests

# Step 2 で取得した CityGML ファイルURLを使用
citygml_url = "https://assets.cms.plateau.reearth.io/assets/.../53394631_bldg_6697_op.gml"
gml_ids = "BLD_xxxx"  # 実際のgml:id（カンマ区切りで複数指定可）

url = "https://api.plateauview.mlit.go.jp/citygml/attributes"
params = {"url": citygml_url, "id": gml_ids}

response = requests.get(url, params=params)
attributes = response.json()
print(attributes)
```

## 次のステップ

- `05-recipes.md`: 具体的なユースケース別レシピ（高さ分布、浸水分析など）
- `06-mesh-codes.md`: メッシュコードの仕組みと計算方法
- `main.py`: 動作確認済みのサンプルコード
- 公式APIドキュメント: https://api.plateauview.mlit.go.jp/docs/
- PLATEAU VIEW で対象エリアを確認: https://plateauview.mlit.go.jp/
