"""
周南市のPLATEAUデータを探索するハンズオン

使い方:
  uv run python explore_shunan.py
"""

import json
from collections import Counter

import requests

BASE_URL = "https://api.plateauview.mlit.go.jp"
SHUNAN_CODE = "35215"


def step1_catalog():
    """Step 1: 周南市のデータセット一覧を確認"""
    print("=" * 60)
    print("Step 1: 周南市のデータセット一覧")
    print("=" * 60)

    datasets = requests.get(f"{BASE_URL}/datacatalog/plateau-datasets").json()["datasets"]
    shunan = [d for d in datasets if d["city_code"] == SHUNAN_CODE]

    print(f"\n周南市のデータセット: {len(shunan)}件")

    types = Counter(d["type"] for d in shunan)
    print("\nデータ種別:")
    for t, count in types.most_common():
        print(f"  {t}: {count}件")

    return shunan


def step2_graphql():
    """Step 2: GraphQLで建物データの詳細を取得"""
    print("\n" + "=" * 60)
    print("Step 2: GraphQLで建物データの詳細を取得")
    print("=" * 60)

    query = """
    query($areaCodes: [AreaCode!], $includeTypes: [String!]) {
      datasets(input: {areaCodes: $areaCodes, includeTypes: $includeTypes}) {
        id
        name
        description
        ... on PlateauDataset {
          year
          city { name code }
          type { code name }
          items { id name url format lod }
        }
      }
    }
    """
    variables = {"areaCodes": [SHUNAN_CODE], "includeTypes": ["bldg"]}
    data = requests.post(
        f"{BASE_URL}/datacatalog/graphql",
        json={"query": query, "variables": variables},
    ).json()

    for ds in data["data"]["datasets"]:
        print(f"\n{ds['name']} ({ds.get('year', 'N/A')}年)")
        print(f"説明: {ds.get('description', 'N/A')[:200]}...")
        print("\n利用可能なアイテム:")
        for item in ds.get("items", []):
            print(f"  {item['name']}: {item['format']} (LOD{item.get('lod', 'N/A')})")
            print(f"    URL: {item['url'][:100]}...")

    return data


def step3_citygml():
    """Step 3: CityGMLファイルを検索（周南市周辺のメッシュ）"""
    print("\n" + "=" * 60)
    print("Step 3: CityGMLファイルを検索")
    print("=" * 60)

    # 周南市は1次メッシュ 5131 に含まれる（緯度34.05度、経度131.8度付近）
    # 2次メッシュ 513106 が中心部、1次メッシュ 5131 で全域カバー
    mesh_code = "5131"

    url = f"{BASE_URL}/datacatalog/citygml/m:{mesh_code}"
    response = requests.get(url, params={"types": "bldg"})

    if response.status_code == 200:
        data = response.json()
        cities = data.get("cities", [])
        shunan_cities = [c for c in cities if c["cityName"] == "周南市"]

        if shunan_cities:
            city = shunan_cities[0]
            files = city["files"]["bldg"]
            print(f"\n周南市 (コード: {city['cityCode']})")
            print(f"  仕様バージョン: {city['spec']}")
            print(f"  データ年度: {city['year']}")
            print(f"  CityGMLファイル数: {len(files)}")
            print(f"\n  最初の5ファイル:")
            for f in files[:5]:
                print(f"    メッシュ {f['code']} (maxLOD: {f['maxLod']})")
            if len(files) > 5:
                print(f"    ... 他 {len(files) - 5}ファイル")
            return city
        else:
            print(f"\nメッシュ {mesh_code} に周南市のデータが見つかりませんでした")
            print(f"見つかった都市: {[c['cityName'] for c in cities]}")
    else:
        print(f"エラー: {response.status_code}")

    return None


def main():
    step1_catalog()
    step2_graphql()
    step3_citygml()

    print("\n" + "=" * 60)
    print("次のステップ")
    print("=" * 60)
    print("""
このスクリプトで周南市のPLATEAUデータの全体像が確認できました。

次にやれること:
  1. CityGMLファイルをダウンロードして属性を分析
  2. 3D Tiles を使って建物を可視化
  3. 洪水浸水想定区域と建物の重ね合わせ分析
  4. GeoPandas で建物の統計分析
""")


if __name__ == "__main__":
    main()
