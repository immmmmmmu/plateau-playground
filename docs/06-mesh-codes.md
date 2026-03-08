# メッシュコードについて

PLATEAUのCityGMLデータはJIS標準地域メッシュコードで管理されている。

## メッシュの種類

| メッシュ | 桁数 | サイズ | 用途 |
|---------|------|--------|------|
| 1次メッシュ | 4桁 | 約80km×80km | 広域 |
| 2次メッシュ | 6桁 | 約10km×10km | 中域 |
| 3次メッシュ（基準） | 8桁 | 約1km×1km | PLATEAU CityGML の基本単位 |

## PLATEAUでの使われ方

CityGMLファイルは通常 **3次メッシュ（8桁）** 単位で分割されている。

```
例: 53394525
  5339 → 1次メッシュ（東京周辺）
  4525 → 2次メッシュ内の位置
```

## 主要都市のメッシュコード例

| 都市 | 1次メッシュ | エリア例 |
|------|-----------|---------|
| 東京（23区） | 5339 | 千代田区: 533946xx |
| 大阪 | 5135 | 中央区: 513506xx |
| 名古屋 | 5236 | 中区: 523606xx |
| 札幌 | 6441 | 中央区: 644142xx |
| 福岡 | 5030 | 博多区: 503044xx |

## APIでのメッシュコード指定

```python
import requests

# 3次メッシュで指定
url = "https://api.plateauview.mlit.go.jp/datacatalog/citygml/m:53394525"
response = requests.get(url, params={"types": "bldg"})

# 2次メッシュで指定（そのメッシュ内の全ファイル）
url = "https://api.plateauview.mlit.go.jp/datacatalog/citygml/m:533945"
response = requests.get(url, params={"types": "bldg"})
```

## メッシュコードの計算

```python
def latlng_to_mesh3(lat: float, lng: float) -> str:
    """緯度経度から3次メッシュコードを計算"""
    # 1次メッシュ
    lat_code = int(lat * 1.5)
    lng_code = int(lng) - 100

    # 2次メッシュ
    lat_rem = lat * 1.5 - lat_code
    lng_rem = lng - int(lng)
    lat2 = int(lat_rem * 8)
    lng2 = int(lng_rem * 8)

    # 3次メッシュ
    lat_rem2 = lat_rem * 8 - lat2
    lng_rem2 = lng_rem * 8 - lng2
    lat3 = int(lat_rem2 * 10)
    lng3 = int(lng_rem2 * 10)

    return f"{lat_code}{lng_code}{lat2}{lng2}{lat3}{lng3}"

# 東京駅の座標
mesh = latlng_to_mesh3(35.6812, 139.7671)
print(f"東京駅のメッシュコード: {mesh}")
```

## 参考

- JIS X 0410: 地域メッシュコード
- 総務省統計局: https://www.stat.go.jp/data/mesh/gaiyou.html
