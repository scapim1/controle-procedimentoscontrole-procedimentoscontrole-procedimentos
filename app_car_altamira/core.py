"""Núcleo do app CAR Altamira (fase 1: uso local, usuário único).
Banco SQLite; geometria em GeoJSON (EPSG:4674); áreas em EPSG:6933 (shapely/pyproj).
CPF nunca é gravado em claro: guarda-se HMAC-SHA256 (busca exata) e a máscara (exibição)."""
import sqlite3, json, hashlib, hmac, os, re, time, unicodedata, datetime
BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'data'); os.makedirs(DATA, exist_ok=True)
DBP = os.path.join(DATA, 'car_altamira.db')
PEPPER_F = os.path.join(DATA, 'pepper.key')
if not os.path.exists(PEPPER_F):
    open(PEPPER_F, 'wb').write(os.urandom(32)); os.chmod(PEPPER_F, 0o600)
PEPPER = open(PEPPER_F, 'rb').read()

SCHEMA = """
CREATE TABLE IF NOT EXISTS imoveis(
 cod_imovel TEXT PRIMARY KEY, status TEXT, condicao TEXT, tipo TEXT, municipio TEXT, cod_ibge INTEGER,
 area_ha REAL, m_fiscal REAL, dat_criacao TEXT, dat_atualizacao TEXT,
 minx REAL, miny REAL, maxx REAL, maxy REAL, cx REAL, cy REAL, geom TEXT, geom_s TEXT,
 fonte TEXT, snapshot TEXT);
CREATE INDEX IF NOT EXISTS i_bbox ON imoveis(minx,maxx,miny,maxy);
CREATE INDEX IF NOT EXISTS i_st ON imoveis(status,tipo);
CREATE TABLE IF NOT EXISTS pessoas(
 id INTEGER PRIMARY KEY, nome TEXT, nome_norm TEXT, cpf_hash TEXT UNIQUE, cpf_mask TEXT, ficticio INTEGER DEFAULT 1, fonte TEXT);
CREATE INDEX IF NOT EXISTS i_nome ON pessoas(nome_norm);
CREATE TABLE IF NOT EXISTS vinculos(
 cod_imovel TEXT, pessoa_id INTEGER, papel TEXT, fonte TEXT, PRIMARY KEY(cod_imovel,pessoa_id,papel));
CREATE TABLE IF NOT EXISTS sobreposicoes(
 a TEXT, b TEXT, area_ha REAL, limiar_ha REAL, calculado_em TEXT, categoria TEXT DEFAULT 'ativos', PRIMARY KEY(a,b));
CREATE TABLE IF NOT EXISTS ocorrencias(
 id TEXT PRIMARY KEY, cod_imovel TEXT, etapa INTEGER, decisao TEXT, ficha TEXT, sha256 TEXT,
 criado_em TEXT, atualizado_em TEXT);
CREATE TABLE IF NOT EXISTS auditoria(
 seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, usuario TEXT, acao TEXT, detalhe TEXT, prev_hash TEXT, hash TEXT);
CREATE TABLE IF NOT EXISTS territorios(
 id INTEGER PRIMARY KEY, nome TEXT, etnia TEXT, fase TEXT, modalidade TEXT, municipio TEXT, area_ha REAL,
 minx REAL, miny REAL, maxx REAL, maxy REAL, geom TEXT, geom_s TEXT, fonte TEXT, snapshot TEXT, props TEXT);
CREATE TABLE IF NOT EXISTS sobreposicoes_ti(
 cod_imovel TEXT, ti_id INTEGER, area_ha REAL, limiar_ha REAL, calculado_em TEXT, PRIMARY KEY(cod_imovel,ti_id));
CREATE INDEX IF NOT EXISTS i_sti ON sobreposicoes_ti(ti_id);
CREATE TABLE IF NOT EXISTS arquivos(
 sha256 TEXT PRIMARY KEY, nome TEXT, bytes INTEGER, origem TEXT, registrado_em TEXT);
"""
def db():
    c = sqlite3.connect(DBP, timeout=30); c.row_factory = sqlite3.Row
    c.executescript(SCHEMA); return c

def norm(s):
    s = unicodedata.normalize('NFD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', s).strip()
def cpf_digits(s): return re.sub(r'\D', '', s or '')
def cpf_hash(s): return hmac.new(PEPPER, cpf_digits(s).encode(), hashlib.sha256).hexdigest()
def cpf_mask(s):
    d = cpf_digits(s); return f'***.{d[3:6]}.{d[6:9]}-**' if len(d) == 11 else '***'
def cpf_valid(s):
    d = cpf_digits(s)
    if len(d) != 11 or len(set(d)) == 1: return False
    for n in (9, 10):
        t = sum(int(d[i]) * (n + 1 - i) for i in range(n)); dv = (t * 10 % 11) % 10
        if dv != int(d[n]): return False
    return True

def audit(c, usuario, acao, detalhe):
    last = c.execute('SELECT hash FROM auditoria ORDER BY seq DESC LIMIT 1').fetchone()
    prev = last['hash'] if last else '0' * 64
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    det = json.dumps(detalhe, ensure_ascii=False, sort_keys=True)
    h = hashlib.sha256((prev + ts + usuario + acao + det).encode()).hexdigest()
    c.execute('INSERT INTO auditoria(ts,usuario,acao,detalhe,prev_hash,hash) VALUES(?,?,?,?,?,?)', (ts, usuario, acao, det, prev, h))

def verify_chain(c):
    prev = '0' * 64
    for r in c.execute('SELECT * FROM auditoria ORDER BY seq'):
        h = hashlib.sha256((prev + r['ts'] + r['usuario'] + r['acao'] + r['detalhe']).encode()).hexdigest()
        if r['prev_hash'] != prev or r['hash'] != h: return False, r['seq']
        prev = r['hash']
    return True, None

# ---------- importação SICAR ----------
def import_geojson(path, usuario='sistema', snapshot=None, limiar_ha=1.0, calc_overlaps=True, log=print):
    from shapely.geometry import shape, mapping
    from shapely.validation import make_valid
    raw = open(path, 'rb').read(); sha = hashlib.sha256(raw).hexdigest()
    d = json.loads(raw); snapshot = snapshot or datetime.date.today().isoformat()
    c = db(); n = 0
    for f in d['features']:
        p = f['properties']; g = shape(f['geometry'])
        if not g.is_valid: g = make_valid(g)
        b = g.bounds; ct = g.representative_point()
        gs = g.simplify(0.0002, preserve_topology=True)
        c.execute('INSERT OR REPLACE INTO imoveis VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
            p['cod_imovel'], p.get('status_imovel'), p.get('condicao'), p.get('tipo_imovel'), p.get('municipio'),
            p.get('cod_municipio_ibge'), p.get('area'), p.get('m_fiscal'), (p.get('dat_criacao') or '')[:10],
            (p.get('data_atualizacao') or '')[:10], b[0], b[1], b[2], b[3], ct.x, ct.y,
            json.dumps(mapping(g)), json.dumps(mapping(gs)), 'SICAR WFS (público)', snapshot)); n += 1
    c.execute('INSERT OR REPLACE INTO arquivos VALUES(?,?,?,?,?)', (sha, os.path.basename(path), len(raw), 'importação SICAR', time.strftime('%Y-%m-%dT%H:%M:%S')))
    audit(c, usuario, 'importar_camada', {'arquivo': os.path.basename(path), 'sha256': sha, 'registros': n, 'snapshot': snapshot})
    c.commit(); log(f'{n} imóveis importados (sha256 {sha[:12]}…)')
    if calc_overlaps: compute_overlaps(c, usuario, limiar_ha, log)
    c.close(); return n

def compute_overlaps(c, usuario='sistema', limiar_ha=1.0, log=print):
    import numpy as np, shapely
    from shapely.geometry import shape
    from shapely.strtree import STRtree
    from shapely.validation import make_valid
    from pyproj import Transformer
    T = Transformer.from_crs(4674, 6933, always_xy=True)
    rows = c.execute("SELECT cod_imovel,geom,status FROM imoveis WHERE tipo='IRU'").fetchall()
    codes, geoms, canc = [], [], []
    for r in rows:
        g = shape(json.loads(r['geom'])); g = g if g.is_valid else make_valid(g)
        geoms.append(shapely.transform(g, lambda a: np.column_stack(T.transform(a[:, 0], a[:, 1])))); codes.append(r['cod_imovel']); canc.append(r['status'] == 'CA')
    tree = STRtree(geoms); c.execute('DELETE FROM sobreposicoes'); k = 0; kc = 0
    now = time.strftime('%Y-%m-%dT%H:%M:%S')
    for i, g in enumerate(geoms):
        for j in tree.query(g):
            if j <= i or (canc[i] and canc[j]): continue  # par cancelado×cancelado não é considerado
            a = g.intersection(geoms[j]).area / 1e4
            if a > limiar_ha:
                a_, b_ = sorted((codes[i], codes[j])); cat = 'cancelado' if (canc[i] or canc[j]) else 'ativos'
                c.execute('INSERT OR REPLACE INTO sobreposicoes VALUES(?,?,?,?,?,?)', (a_, b_, round(a, 4), limiar_ha, now, cat)); k += cat == 'ativos'; kc += cat == 'cancelado'
    audit(c, usuario, 'calcular_sobreposicoes', {'limiar_ha': limiar_ha, 'universo': 'IRU; pares entre não cancelados (categoria ativos) e cancelado×não cancelado (categoria cancelado)', 'crs': 'EPSG:6933', 'pares_ativos': k, 'pares_com_cancelado': kc})
    c.commit(); log(f'{k} pares (não cancelados) + {kc} pares com cancelado, interseção > {limiar_ha} ha')


# ---------- terras indígenas (camada FUNAI) ----------
def _pick(p, *keys):
    low = {k.lower(): v for k, v in p.items()}
    for k in keys:
        if low.get(k) not in (None, ''): return low[k]
    return None

def import_ti(path, usuario='sistema', snapshot=None, limiar_ha=1.0, log=print):
    """Importa polígonos de terras indígenas (GeoJSON do serviço Funai:tis_poligonais) que tocam o extent dos imóveis e calcula interseções."""
    from shapely.geometry import shape, mapping, box
    from shapely.validation import make_valid
    raw = open(path, 'rb').read(); sha = hashlib.sha256(raw).hexdigest(); d = json.loads(raw)
    snapshot = snapshot or datetime.date.today().isoformat(); c = db()
    e = c.execute("SELECT MIN(minx),MIN(miny),MAX(maxx),MAX(maxy) FROM imoveis WHERE fonte LIKE 'SICAR%'").fetchone()
    ebox = box(e[0], e[1], e[2], e[3]); c.execute('DELETE FROM territorios'); n = 0
    for f in d['features']:
        if not f.get('geometry'): continue
        g = shape(f['geometry']); g = g if g.is_valid else make_valid(g)
        if not g.intersects(ebox): continue
        p = f['properties']; b = g.bounds
        c.execute('INSERT INTO territorios(nome,etnia,fase,modalidade,municipio,area_ha,minx,miny,maxx,maxy,geom,geom_s,fonte,snapshot,props) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
            _pick(p, 'terrai_nom', 'nome', 'nome_ti', 'ti_nome'), _pick(p, 'etnia_nome', 'etnia'), _pick(p, 'fase_ti', 'fase', 'fase_ti_nom'), _pick(p, 'modalidade_ti', 'modalidade'),
            _pick(p, 'municipio_nom', 'municipio'), _pick(p, 'superficie_perimetro_ha', 'superficie', 'area_ha'), b[0], b[1], b[2], b[3],
            json.dumps(mapping(g)), json.dumps(mapping(g.simplify(0.0005, preserve_topology=True))), 'FUNAI (geoserviço público)', snapshot, json.dumps(p, ensure_ascii=False))); n += 1
    c.execute('INSERT OR REPLACE INTO arquivos VALUES(?,?,?,?,?)', (sha, os.path.basename(path), len(raw), 'importação FUNAI', time.strftime('%Y-%m-%dT%H:%M:%S')))
    audit(c, usuario, 'importar_territorios', {'arquivo': os.path.basename(path), 'sha256': sha, 'territorios_no_extent': n, 'snapshot': snapshot})
    c.commit(); log(f'{n} territórios indígenas no extent dos imóveis (sha256 {sha[:12]}…)')
    compute_ti(c, usuario, limiar_ha, log); c.close(); return n

def compute_ti(c, usuario='sistema', limiar_ha=1.0, log=print):
    import numpy as np, shapely
    from shapely.geometry import shape
    from shapely.strtree import STRtree
    from shapely.validation import make_valid
    from pyproj import Transformer
    T = Transformer.from_crs(4674, 6933, always_xy=True)
    pr = lambda g: shapely.transform(g if g.is_valid else make_valid(g), lambda a: np.column_stack(T.transform(a[:, 0], a[:, 1])))
    tis = [(r['id'], pr(shape(json.loads(r['geom'])))) for r in c.execute('SELECT id,geom FROM territorios')]
    c.execute('DELETE FROM sobreposicoes_ti'); k = 0
    if tis:
        tree = STRtree([g for _, g in tis]); now = time.strftime('%Y-%m-%dT%H:%M:%S')
        for r in c.execute("SELECT cod_imovel,geom FROM imoveis WHERE tipo='IRU' AND status!='CA'").fetchall():
            g = pr(shape(json.loads(r['geom'])))
            for j in tree.query(g):
                a = g.intersection(tis[j][1]).area / 1e4
                if a > limiar_ha: c.execute('INSERT OR REPLACE INTO sobreposicoes_ti VALUES(?,?,?,?,?)', (r['cod_imovel'], tis[j][0], round(a, 4), limiar_ha, now)); k += 1
    audit(c, usuario, 'calcular_interseccoes_ti', {'limiar_ha': limiar_ha, 'universo': 'IRU não cancelados', 'crs': 'EPSG:6933', 'pares': k})
    c.commit(); log(f'{k} interseções IRU × terra indígena > {limiar_ha} ha')
