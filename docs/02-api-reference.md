# PLATEAU API リファレンス

ベースURL: `https://api.plateauview.mlit.go.jp`
ドキュメント: https://api.plateauview.mlit.go.jp/docs/

**認証不要** で全エンドポイントにアクセスできる。

## REST API

### データカタログ API

#### 全データセット一覧

```
GET /datacatalog/plateau-datasets
```

3D Tiles/MVT データセットの一覧をJSONで返す。
各レコードに ID、名称、都道府県/市区町村、タイプ、URL、LOD、テクスチャ有無、フォーマット、仕様バージョンが含まれる。

#### CityGMLファイル検索

```
GET /datacatalog/citygml/{conditions}
```

条件でCityGMLファイルのURLを取得。

**conditions の指定方法:**
- メッシュコード: `m:533935`
- 空間ID: 指定可能
- 座標: 経緯度
- 市区町村コード: JISコード

**クエリパラメータ:**
- `types`: データ種別（例: `bldg,tran,luse`）

### CityGML Pack API（非同期ダウンロード）

```
POST /citygml/pack
```
CityGMLファイルURLのリストからZIPバンドルを非同期作成。pack IDを返す。

```
GET /citygml/pack/{id}/status
```
ステータス確認: `accepted` → `processing` → `succeeded` / `failed`
`progress` フィールドで進捗率（0.0〜1.0）を確認。

```
GET /citygml/pack/{id}.zip
```
完了したZIPをダウンロード（302リダイレクト）。

### CityGML 属性 API

```
GET /citygml/attributes?url={citygml_url}&id={gml_id1,gml_id2}
```
CityGMLファイルURLとgml:idから、地物の属性・バウンディングボックスを取得。

```
GET /citygml/features?sid={spatial_id}
```
空間IDに交差する地物IDのリスト。

```
GET /citygml/spatialid_attributes?sid={spatial_id}&type={type}
```
空間ID + データ種別から属性を一括取得（上記2つを統合したエンドポイント）。

## GraphQL API

```
POST /datacatalog/graphql
Content-Type: application/json

{
  "query": "{ datasets { id name city { name } } }",
  "variables": {}
}
```

GraphQL Playground（ブラウザUI）:
```
GET /datacatalog/graphql
```

## MCP Server

AIクライアント統合用のMCPサーバー:
```
http://api.plateauview.mlit.go.jp/mcp
```

Claude Code から直接PLATEAUデータを検索・取得できる。
設定ガイド: https://github.com/Project-PLATEAU/plateau-streaming-tutorial/blob/main/mcp/plateau-mcp.md
