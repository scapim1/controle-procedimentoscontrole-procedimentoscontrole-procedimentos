#!/usr/bin/env python3
"""Importa a camada de terras indígenas (GeoJSON do serviço Funai:tis_poligonais) e calcula interseções com os IRU.
Uso: python import_ti.py caminho\\tis.geojson"""
import sys, core
core.import_ti(sys.argv[1])
