#!/usr/bin/env python3
"""Servidor local (somente 127.0.0.1). Uso: python3 server.py [--porta 8765] [--usuario "Nome"]"""
import json, os, sys, hashlib, argparse, re, datetime, mimetypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import core
ST = os.path.join(core.BASE, 'static')
USER = 'usuario-local'

def rows(c, sql, a=()): return [dict(r) for r in c.execute(sql, a).fetchall()]

def api_search(q):
    c = core.db(); where = []; args = []
    txt = (q.get('q', [''])[0]).strip(); mode = 'geral'
    if txt:
        d = core.cpf_digits(txt)
        if len(d) == 11:  # busca exata por CPF (hash)
            mode = 'cpf'
            where.append('cod_imovel IN (SELECT v.cod_imovel FROM vinculos v JOIN pessoas p ON p.id=v.pessoa_id WHERE p.cpf_hash=?)'); args.append(core.cpf_hash(d))
        elif txt.upper().startswith('PA-') or re.fullmatch(r'[0-9A-Fa-f]{6,}', txt):
            mode = 'codigo'; where.append('cod_imovel LIKE ?'); args.append('%' + txt.upper() + '%')
        else:
            mode = 'nome'
            where.append('cod_imovel IN (SELECT v.cod_imovel FROM vinculos v JOIN pessoas p ON p.id=v.pessoa_id WHERE p.nome_norm LIKE ?)'); args.append('%' + core.norm(txt) + '%')
    for k, col in (('status', 'status'), ('tipo', 'tipo'), ('condicao', 'condicao')):
        v = q.get(k, [''])[0]
        if v: where.append(f'{col}=?'); args.append(v)
    bb = q.get('bbox', [''])[0]
    if bb:
        x0, y0, x1, y1 = map(float, bb.split(','))
        where.append('maxx>=? AND minx<=? AND maxy>=? AND miny<=?'); args += [x0, x1, y0, y1]
    if q.get('so_sobrepostos', [''])[0] == '1':
        where.append('(cod_imovel IN (SELECT a FROM sobreposicoes) OR cod_imovel IN (SELECT b FROM sobreposicoes))')
    if q.get('so_ti', [''])[0] == '1': where.append('cod_imovel IN (SELECT cod_imovel FROM sobreposicoes_ti)')
    if q.get('ti', [''])[0]: where.append('cod_imovel IN (SELECT cod_imovel FROM sobreposicoes_ti WHERE ti_id=?)'); args.append(int(q['ti'][0]))
    amin = q.get('area_min', [''])[0]
    if amin: where.append('area_ha>=?'); args.append(float(amin))
    lim = min(int(q.get('limite', ['500'])[0]), 3000)
    sql = 'SELECT cod_imovel,status,condicao,tipo,area_ha,m_fiscal,dat_criacao,cx,cy,minx,miny,maxx,maxy FROM imoveis' + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY area_ha DESC LIMIT ?'
    res = rows(c, sql, args + [lim]); tot = c.execute('SELECT COUNT(*) FROM imoveis' + (' WHERE ' + ' AND '.join(where) if where else ''), args).fetchone()[0]
    core.audit(c, USER, 'consulta', {'modo': mode, 'q': ('<cpf>' if mode == 'cpf' else txt), 'filtros': {k: v[0] for k, v in q.items() if k not in ('q',)}, 'resultados': tot}); c.commit(); c.close()
    return {'total': tot, 'itens': res, 'modo': mode}

def api_map(q):
    c = core.db(); x0, y0, x1, y1 = map(float, q['bbox'][0].split(','))
    zoomS = float(q.get('res', ['0'])[0])
    r = rows(c, 'SELECT cod_imovel,status,tipo,geom_s FROM imoveis WHERE maxx>=? AND minx<=? AND maxy>=? AND miny<=? LIMIT 6000', (x0, x1, y0, y1))
    ov = set(x['a'] for x in rows(c, 'SELECT a FROM sobreposicoes')) | set(x['b'] for x in rows(c, 'SELECT b FROM sobreposicoes'))
    tiset = set(x['cod_imovel'] for x in rows(c, 'SELECT cod_imovel FROM sobreposicoes_ti'))
    c.close()
    return [{'c': x['cod_imovel'], 's': x['status'], 't': x['tipo'], 'o': x['cod_imovel'] in ov, 'ti': x['cod_imovel'] in tiset, 'g': json.loads(x['geom_s'])} for x in r]

def api_ti_map(q):
    c = core.db(); x0, y0, x1, y1 = map(float, q['bbox'][0].split(','))
    r = rows(c, 'SELECT id,nome,fase,geom_s FROM territorios WHERE maxx>=? AND minx<=? AND maxy>=? AND miny<=?', (x0, x1, y0, y1)); c.close()
    return [{'id': x['id'], 'n': x['nome'], 'f': x['fase'], 'g': json.loads(x['geom_s'])} for x in r]

def api_ti_lista():
    c = core.db()
    r = rows(c, '''SELECT t.id,t.nome,t.fase,t.modalidade,t.etnia,t.area_ha,COUNT(s.cod_imovel) imoveis,ROUND(SUM(s.area_ha),2) soma_ha
                   FROM territorios t LEFT JOIN sobreposicoes_ti s ON s.ti_id=t.id GROUP BY t.id ORDER BY soma_ha DESC''')
    c.close(); return r

def api_imovel(cod):
    c = core.db(); r = c.execute('SELECT * FROM imoveis WHERE cod_imovel=?', (cod,)).fetchone()
    if not r: return None
    d = dict(r); d['geom'] = json.loads(d['geom_s']); del d['geom_s']
    d['vinculos'] = rows(c, 'SELECT p.id,p.nome,p.cpf_mask,p.ficticio,v.papel,v.fonte FROM vinculos v JOIN pessoas p ON p.id=v.pessoa_id WHERE v.cod_imovel=?', (cod,))
    d['sobreposicoes'] = rows(c, 'SELECT CASE WHEN a=? THEN b ELSE a END AS outro, area_ha, categoria FROM sobreposicoes WHERE a=? OR b=? ORDER BY area_ha DESC', (cod, cod, cod))
    for o in d['sobreposicoes']:
        x = c.execute('SELECT status,condicao,area_ha,dat_criacao FROM imoveis WHERE cod_imovel=?', (o['outro'],)).fetchone(); o.update(dict(x) if x else {})
    d['terras_indigenas'] = rows(c, 'SELECT t.id,t.nome,t.fase,t.modalidade,s.area_ha FROM sobreposicoes_ti s JOIN territorios t ON t.id=s.ti_id WHERE s.cod_imovel=? ORDER BY s.area_ha DESC', (cod,))
    d['ocorrencias'] = rows(c, 'SELECT id,etapa,decisao,atualizado_em FROM ocorrencias WHERE cod_imovel=? ORDER BY atualizado_em DESC', (cod,))
    core.audit(c, USER, 'ver_imovel', {'cod_imovel': cod}); c.commit(); c.close(); return d

def api_pessoas(q):
    c = core.db(); txt = q.get('q', [''])[0].strip(); d = core.cpf_digits(txt)
    if len(d) == 11: r = rows(c, 'SELECT id,nome,cpf_mask,ficticio FROM pessoas WHERE cpf_hash=?', (core.cpf_hash(d),))
    else: r = rows(c, 'SELECT id,nome,cpf_mask,ficticio FROM pessoas WHERE nome_norm LIKE ? LIMIT 100', ('%' + core.norm(txt) + '%',))
    for p in r: p['imoveis'] = rows(c, 'SELECT i.cod_imovel,i.status,i.area_ha,v.papel FROM vinculos v JOIN imoveis i ON i.cod_imovel=v.cod_imovel WHERE v.pessoa_id=?', (p['id'],))
    core.audit(c, USER, 'consulta_pessoa', {'modo': 'cpf' if len(d) == 11 else 'nome', 'q': '<cpf>' if len(d) == 11 else txt, 'resultados': len(r)}); c.commit(); c.close(); return r

def api_stats():
    c = core.db(); s = {'imoveis': c.execute('SELECT COUNT(*) FROM imoveis').fetchone()[0],
      'por_status': rows(c, 'SELECT status,COUNT(*) n,ROUND(SUM(area_ha)) ha FROM imoveis GROUP BY status'),
      'por_tipo': rows(c, 'SELECT tipo,COUNT(*) n FROM imoveis GROUP BY tipo'),
      'condicoes': rows(c, 'SELECT condicao,COUNT(*) n FROM imoveis GROUP BY condicao ORDER BY n DESC'),
      'pares': c.execute("SELECT COUNT(*) FROM sobreposicoes WHERE categoria='ativos'").fetchone()[0], 'pessoas': c.execute('SELECT COUNT(*) FROM pessoas').fetchone()[0],
      'imoveis_ti': c.execute('SELECT COUNT(DISTINCT cod_imovel) FROM sobreposicoes_ti').fetchone()[0], 'territorios': c.execute('SELECT COUNT(*) FROM territorios').fetchone()[0],
      'ocorrencias': c.execute('SELECT COUNT(*) FROM ocorrencias').fetchone()[0],
      'snapshot': (c.execute('SELECT MAX(snapshot) FROM imoveis').fetchone()[0]),
      'extent': list(c.execute('SELECT MIN(minx),MIN(miny),MAX(maxx),MAX(maxy) FROM imoveis').fetchone())}
    c.close(); return s

def save_oc(body):
    c = core.db(); ficha = body['ficha']; _id = ficha.get('id') or 'OC-' + datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    raw = json.dumps(ficha, ensure_ascii=False, sort_keys=True); sha = hashlib.sha256(raw.encode()).hexdigest(); now = datetime.datetime.now().isoformat(timespec='seconds')
    old = c.execute('SELECT 1 FROM ocorrencias WHERE id=?', (_id,)).fetchone()
    cod = ficha.get('carId') or body.get('cod_imovel') or ''
    m = re.search(r'PA-\d{7}-[0-9A-Z]{32}', cod.upper()); cod = m.group(0) if m else body.get('cod_imovel')
    if old: c.execute('UPDATE ocorrencias SET cod_imovel=?,etapa=?,decisao=?,ficha=?,sha256=?,atualizado_em=? WHERE id=?', (cod, body.get('etapa', 0), ficha.get('decision', ''), raw, sha, now, _id))
    else: c.execute('INSERT INTO ocorrencias VALUES(?,?,?,?,?,?,?,?)', (_id, cod, body.get('etapa', 0), ficha.get('decision', ''), raw, sha, now, now))
    core.audit(c, USER, 'salvar_ocorrencia' if old else 'criar_ocorrencia', {'id': _id, 'sha256': sha, 'cod_imovel': cod}); c.commit(); c.close()
    return {'id': _id, 'sha256': sha}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype='application/json'):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type', ctype + '; charset=utf-8'); self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store'); self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'")
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query); p = u.path
        try:
            if p == '/api/stats': return self.send(200, api_stats())
            if p == '/api/search': return self.send(200, api_search(q))
            if p == '/api/map': return self.send(200, api_map(q))
            if p == '/api/ti_map': return self.send(200, api_ti_map(q))
            if p == '/api/ti': return self.send(200, api_ti_lista())
            if p == '/api/pessoas': return self.send(200, api_pessoas(q))
            if p.startswith('/api/imovel/'):
                r = api_imovel(p.split('/')[-1]); return self.send(200 if r else 404, r or {'erro': 'não encontrado'})
            if p == '/api/ocorrencia':
                c = core.db(); r = c.execute('SELECT * FROM ocorrencias WHERE id=?', (q['id'][0],)).fetchone(); c.close()
                return self.send(200 if r else 404, dict(r) if r else {'erro': 'não encontrada'})
            if p == '/api/ocorrencias':
                c = core.db(); r = rows(c, 'SELECT id,cod_imovel,etapa,decisao,sha256,atualizado_em FROM ocorrencias ORDER BY atualizado_em DESC'); c.close(); return self.send(200, r)
            if p == '/api/auditoria':
                c = core.db(); r = rows(c, 'SELECT seq,ts,usuario,acao,detalhe,hash FROM auditoria ORDER BY seq DESC LIMIT 300'); ok, bad = core.verify_chain(c); c.close(); return self.send(200, {'itens': r, 'cadeia_integra': ok, 'seq_invalida': bad})
            f = os.path.join(ST, 'index.html' if p in ('/', '') else p.lstrip('/'))
            if os.path.commonpath([os.path.realpath(f), ST]) != ST or not os.path.isfile(f): return self.send(404, b'nao encontrado', 'text/plain')
            return self.send(200, open(f, 'rb').read(), mimetypes.guess_type(f)[0] or 'application/octet-stream')
        except Exception as e: return self.send(500, {'erro': str(e)})
    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length', 0)); assert n < 400_000_000; body = json.loads(self.rfile.read(n) or b'{}')
            if self.path == '/api/ocorrencia': return self.send(200, save_oc(body))
            if self.path == '/api/importar_ti':
                if not body.get('features'): return self.send(400, {'erro': 'arquivo não parece GeoJSON de territórios'})
                path = os.path.join(core.DATA, 'territorios_indigenas_importado.geojson'); open(path, 'w').write(json.dumps(body))
                nn = core.import_ti(path, usuario=USER, snapshot=datetime.date.today().isoformat(), log=lambda *a: None)
                return self.send(200, {'territorios': nn})
            return self.send(404, {'erro': 'rota'})
        except Exception as e: return self.send(500, {'erro': str(e)})

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--porta', type=int, default=8765); ap.add_argument('--usuario', default='usuario-local'); a = ap.parse_args()
    USER = a.usuario; print(f'CAR Altamira — http://127.0.0.1:{a.porta}  (usuário: {USER})  Ctrl+C para sair')
    ThreadingHTTPServer(('127.0.0.1', a.porta), H).serve_forever()
