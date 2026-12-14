#!/usr/bin/env python3
"""Baixa a camada pública de imóveis do SICAR (WFS) para um município do Pará e grava um GeoJSON.
Uso: python3 fetch_sicar.py 1500602 data/altamira.geojson   (1500602 = Altamira)
Depois: python3 -c "import core; core.import_geojson('data/altamira.geojson')" """
import sys, json, urllib.request, datetime
mun, out = sys.argv[1], sys.argv[2]
base = 'https://geoserver.car.gov.br/geoserver/sicar/ows'
feats = []; start = 0
while True:
    url = (f'{base}?service=WFS&version=1.0.0&request=GetFeature&typeName=sicar:sicar_imoveis_pa&outputFormat=application/json'
           f'&CQL_FILTER=cod_municipio_ibge={mun}&sortBy=cod_imovel&startIndex={start}&maxFeatures=1000')
    d = json.load(urllib.request.urlopen(url, timeout=180)); n = len(d['features']); feats += d['features']; print(start, n)
    if n < 1000: break
    start += 1000
json.dump({'type': 'FeatureCollection', 'features': feats}, open(out, 'w'))
print(len(feats), 'imóveis em', out, '· data da consulta', datetime.date.today())
