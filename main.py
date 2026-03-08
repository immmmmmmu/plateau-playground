"""PLATEAU オープンデータ API の基本操作サンプル"""

import json

import requests

BASE_URL = "https://api.plateauview.mlit.go.jp"
GRAPHQL_URL = f"{BASE_URL}/datacatalog/graphql"


def get_datasets() -> list[dict]:
    """データカタログから全データセット一覧を取得"""
    response = requests.get(f"{BASE_URL}/datacatalog/plateau-datasets")
    response.raise_for_status()
    return response.json()["datasets"]


def get_citygml_files(mesh_code: str, types: str = "bldg") -> dict:
    """メッシュコードからCityGMLファイルURLを検索"""
    url = f"{BASE_URL}/datacatalog/citygml/m:{mesh_code}"
    response = requests.get(url, params={"types": types})
    response.raise_for_status()
    return response.json()


def graphql_query(query: str, variables: dict | None = None) -> dict:
    """GraphQL APIにクエリを送信"""
    payload = {"query": query}
    if variables:
        payload["variables"] = variables
    response = requests.post(GRAPHQL_URL, json=payload)
    response.raise_for_status()
    return response.json()


def search_city_datasets(area_code: str, types: list[str] | None = None) -> list[dict]:
    """市区町村コードでデータセットを検索（GraphQL）"""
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
          items {
            id name url format lod
          }
        }
      }
    }
    """
    variables = {"areaCodes": [area_code]}
    if types:
        variables["includeTypes"] = types
    data = graphql_query(query, variables)
    return data["data"]["datasets"]


def main():
    from collections import Counter

    print("=== PLATEAU データカタログ ===\n")

    datasets = get_datasets()
    print(f"総データセット数: {len(datasets)}件")

    types = Counter(d["type_en"] for d in datasets)
    print("\nデータ種別:")
    for t, count in types.most_common(10):
        print(f"  {t}: {count}件")

    prefs = Counter(d["pref"] for d in datasets)
    print(f"\n都道府県数: {len(prefs)}")

    print("\n=== 千代田区の建物データ（GraphQL） ===\n")
    city_datasets = search_city_datasets("13101", types=["bldg"])
    for ds in city_datasets:
        print(f"{ds['name']} ({ds.get('year', 'N/A')}年)")
        for item in ds.get("items", []):
            print(f"  {item['name']}: {item['format']} (LOD{item.get('lod', 'N/A')})")

    print("\n=== CityGMLファイル検索（メッシュコード 533946） ===\n")
    citygml = get_citygml_files("533946")
    for city in citygml.get("cities", []):
        files = city.get("files", {}).get("bldg", [])
        print(f"{city['cityName']} ({city['cityCode']}): {len(files)}ファイル")
        for f in files[:3]:
            print(f"  メッシュ {f['code']} (maxLOD: {f['maxLod']})")
        if len(files) > 3:
            print(f"  ... 他 {len(files) - 3}ファイル")


if __name__ == "__main__":
    main()
