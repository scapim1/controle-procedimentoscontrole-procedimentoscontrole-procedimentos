# Baixa a camada de terras indígenas da FUNAI (geoserviço público) para a pasta data\ — execute no PowerShell do seu PC.
# Uso (dentro da pasta app_car_altamira):  powershell -ExecutionPolicy Bypass -File .\baixar_terras_indigenas.ps1
$ErrorActionPreference = 'Stop'
$dest = Join-Path $PSScriptRoot 'data\tis_funai.geojson'
$url = 'https://geoserver.funai.gov.br/geoserver/Funai/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=Funai:tis_poligonais&outputFormat=application/json'
Write-Host 'Baixando camada Funai:tis_poligonais (pode levar alguns minutos)...'
Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing -TimeoutSec 600
Write-Host ('Arquivo salvo em ' + $dest + ' (' + [math]::Round((Get-Item $dest).Length/1MB,1) + ' MB)')
Write-Host 'Agora abra o app, aba Painel, e clique em "Importar camada de terras indígenas" escolhendo esse arquivo.'
