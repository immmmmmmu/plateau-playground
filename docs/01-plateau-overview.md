# PLATEAU 概要

## PLATEAUとは

国土交通省が主導する **日本全国の3D都市モデル** のオープンデータプロジェクト。
デジタルツイン基盤として、全国200以上の都市の建物・道路・地形・災害情報などを無料で提供している。

公式サイト: https://www.mlit.go.jp/plateau/

## 提供データの種類

| コード | 名称 | 内容 |
|--------|------|------|
| `bldg` | 建築物 | 建物の3Dモデル（LOD0〜2、テクスチャ、属性情報） |
| `tran` | 道路 | 道路・交通ネットワーク |
| `luse` | 土地利用 | 土地利用区分 |
| `dem` | 地形 | 数値標高モデル（DEM） |
| `fld` | 洪水浸水想定区域 | 洪水ハザード情報 |
| `urf` | 都市計画決定情報 | 用途地域・都市計画 |
| `frn` | 都市設備 | 街路灯・ベンチなどの設備 |
| `veg` | 植生 | 樹木・植栽 |
| `brid` | 橋梁 | 橋 |
| `htd` | 高潮浸水想定区域 | 高潮ハザード |
| `tnm` | 津波浸水想定 | 津波ハザード |
| `lsld` | 土砂災害警戒区域 | 土砂災害ハザード |

最も広くカバーされているのは **建築物（bldg）** で、LOD0（建物フットプリント）、LOD1（箱型押し出し）、LOD2（屋根形状＋テクスチャ）がある。

## LOD（Level of Detail）とは

3Dモデルの詳細度を表す指標：

- **LOD0**: 2D平面（建物のフットプリント）
- **LOD1**: 箱型の3D（建物の高さ情報あり）
- **LOD2**: 屋根の形状を再現した3D（テクスチャ付きの場合もある）
- **LOD3**: 壁面・窓などの詳細な3D（一部の都市のみ）

## データフォーマット

| フォーマット | 説明 | 用途 |
|-------------|------|------|
| **CityGML 2.0** | OGC標準のXML形式。PLATEAUの主要フォーマット | 属性を含む本格的な分析 |
| **3D Tiles 1.0** | Cesiumストリーミング形式 | Web・3D可視化 |
| **MVT** | Mapbox Vector Tiles | 2D/2.5D Webマップ |
| **GeoJSON** | 標準的なGeoJSON | Web開発・分析 |
| **GeoPackage** | OGC SQLiteコンテナ | GISデスクトップ |
| **Shapefile** | レガシーGIS形式 | ArcGIS, QGIS |

## データ取得方法

1. **G空間情報センター（CKAN）**: https://www.geospatial.jp/ckan/dataset/plateau
   - 手動ダウンロード向け
2. **PLATEAU VIEW API**: https://api.plateauview.mlit.go.jp/docs/
   - プログラムからのアクセス（認証不要）
3. **PLATEAU VIEW**: https://plateauview.mlit.go.jp/
   - ブラウザで3D都市モデルを閲覧
