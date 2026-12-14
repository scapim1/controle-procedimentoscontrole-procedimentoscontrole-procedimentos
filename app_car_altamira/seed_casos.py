"""Cadastra 10 ocorrências de demonstração com encaminhamentos distintos.
 - 2 casos com cadastros REAIS do SICAR (A e C), com a ficha produzida a partir dos dados públicos.
 - 8 casos com imóveis FICTÍCIOS (código PA-0000000-FICTICIODEMO..), fatos hipotéticos, para ilustrar os demais encaminhamentos
   sem atribuir fatos a cadastros reais. Uso: python3 seed_casos.py (após importar a camada e rodar seed_demo.py)"""
import json, os, hashlib, datetime, math
import core
B = os.path.dirname(os.path.abspath(__file__))
c = core.db()
ext = c.execute('SELECT MIN(minx),MIN(miny),MAX(maxx),MAX(maxy) FROM imoveis WHERE fonte LIKE "SICAR%"').fetchone()
def livre(x, y, s=0.012):
    return c.execute('SELECT 1 FROM imoveis WHERE maxx>=? AND minx<=? AND maxy>=? AND miny<=? AND fonte LIKE "SICAR%" LIMIT 1', (x - .005, x + s + .005, y - .005, y + s + .005)).fetchone() is None
spots = []; y = ext[3] - 0.05
while y > ext[1] and len(spots) < 8:
    x = ext[0] + 0.05
    while x < ext[2] and len(spots) < 8:
        if livre(x, y): spots.append((x, y)); x += 0.08
        x += 0.04
    y -= 0.07
assert len(spots) == 8, len(spots)
FICT = []  # (n, status, condicao)
def cod(n): return f'PA-0000000-FICTICIODEMO{n:02d}' + '0' * 18
def mk_imovel(n, st, cond, x, y, s=0.012):
    ring = [[x, y], [x + s, y], [x + s, y + s * .9], [x, y + s * .9], [x, y]]
    g = {'type': 'Polygon', 'coordinates': [ring]}
    area = (s * 111.32 * math.cos(math.radians(abs(y)))) * (s * .9 * 110.57) * 100
    c.execute('INSERT OR REPLACE INTO imoveis VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (cod(n), st, cond, 'IRU', 'Altamira', 1500602, area, area / 75, '2026-11-01', '2026-11-01',
        x, y, x + s, y + s * .9, x + s / 2, y + s * .45, json.dumps(g), json.dumps(g), 'FICTÍCIO (demonstração, geometria sintética)', '2026-12-14'))
for i, (x, y) in enumerate(spots, 1):
    mk_imovel(i, 'AT' if i % 3 else 'PE', 'Aguardando análise' if i % 2 else 'Analisado, aguardando atendimento a notificação', x, y)

STN = {'AT': 'Ativo', 'PE': 'Pendente', 'SU': 'Suspenso', 'CA': 'Cancelado'}
def base(n, oid, **kw):
    r = c.execute('SELECT * FROM imoveis WHERE cod_imovel=?', (cod(n),)).fetchone()
    d = dict(id=oid, date='2026-12-14T10:00', unit='Analista PPGEDAM (cenário fictício)', channel='Canal fictício — não enviar', municipality='Altamira/PA',
        source='Imóvel FICTÍCIO ' + cod(n) + ' (geometria sintética). Fatos hipotéticos para demonstração; não correspondem a cadastro real.',
        sourceDate='Cenário de demonstração — 14/12/2026', urgent='nao', urgency='Sem urgência no cenário.', carId=cod(n), modality='IRU', status=STN[r['status']], condition=r['condicao'],
        filters='Demonstração; sem universo real', integrity='sim', ref='EPSG:4674 / EPSG:6933', layers='Camada sintética de demonstração', docs='Arquivos fictícios',
        limits='Cenário hipotético: nenhum dado, fato ou pessoa é real.', spatial='sim', operation='Cálculo hipotético documentado (fictício)', area='0', threshold='> 1 ha (triagem)', projection='EPSG:6933',
        map='MAPA-FICT-' + oid[-3:], repro='sim', spatialLimits='Dados sintéticos.', territory='A confirmar', carDate='01/11/2026', coverDate='Não analisada', recognitionDate='A confirmar',
        territoryBasis='A obter', hypothesis='Hipóteses não verificadas; nada é afirmado.', envScope='unknown', federal='incerto', basis='', priority='Atenção específica',
        priorityWhy='Relevância, qualidade e possibilidade de atuação avaliadas no cenário fictício.', authorized='sim', access='Finalidade específica; sem dados pessoais reais.',
        returnChannel='Canal institucional a pactuar', due='A pactuar', sentDate='2026-12-14', issues=[], attachments='Mapa e memória de cálculo fictícios', attachments_note='')
    d.update(kw); return d
F = []  # (n, etapa, ficha)
F.append((1, 5, base(1, 'CAR-ALT-2026-004', issues=['ti'], question='Qual a categoria e a fase do território indígena que coincide com este imóvel fictício?',
 description='Cenário fictício: polígono sintético coincide, em 40 ha hipotéticos, com território da base indígena.', observed='Coincidência geométrica hipotética entre imóvel e território.', area='40',
 territory='Território fictício; fase a confirmar com a FUNAI.', recipient='FUNAI', decision='Solicitar esclarecimento', request='FUNAI: confirmar categoria, fase, limites, ato e referência temporal.',
 decisionWhy='Coincidência espacial não prova ocupação ilícita; consulta ao órgão competente.', returnType='Aguardando retorno', pending='Acompanhar retorno em 30 dias.')))
F.append((2, 6, base(2, 'CAR-ALT-2026-005', issues=['ti', 'cad'], question='A interseção com território indígena e a condição cadastral exigem esclarecimentos de órgãos distintos?',
 description='Cenário fictício: imóvel pendente cujo polígono intersecta território indígena; condição cadastral ainda não concluída.', observed='Interseção hipotética de 15 ha e condição aguardando notificação.', area='15',
 recipient='FUNAI\nSEMAS-PA', decision='Solicitar esclarecimento', request='FUNAI: fase e limite do território. SEMAS-PA: situação/condição e eventual retificação.',
 decisionWhy='Duas questões, dois órgãos competentes; sem remessa indistinta.', returnType='Esclarecimento suficiente', returnDate='2027-01-15', returnBy='FUNAI e SEMAS-PA (retorno simulado)',
 answer='Retorno simulado: fase confirmada; retificação cadastral solicitada.', action='Retificação solicitada ao titular (simulado).', pending='Acompanhar retificação.', review='Classificação mantida; v1 preservada.',
 close='Esclarecimento suficiente', closeDate='2027-02-10', closeWhy='Dúvida esclarecida pelos órgãos. Não encerra procedimento próprio de qualquer órgão.', learning='Registrar a data de reconhecimento do território.', reviewer='Coordenação do piloto')))
F.append((3, 4, base(3, 'CAR-ALT-2026-006', issues=['env'], envScope='federal', federal='sim',
 basis='Cenário hipotético: possível interesse direto da União (área contígua a unidade federal fictícia); verificar CF art. 109 e LC 140/2011.',
 question='O alerta hipotético de supressão de vegetação exige avaliação de fiscalização federal?', description='Alerta fictício de mudança de cobertura em 25 ha, sem constatação.', observed='Alerta hipotético; autorização e data não verificadas.', area='25',
 recipient='IBAMA — avaliação de atribuição', decision='Avaliar fiscalização', request='IBAMA: avaliar a atribuição e a necessidade de fiscalização.', decisionWhy='Elementos hipotéticos de atribuição federal; indicação não confirma competência.')))
F.append((4, 5, base(4, 'CAR-ALT-2026-007', issues=['env'], envScope='state', question='O alerta hipotético exige atuação do órgão ambiental estadual?',
 description='Alerta fictício de supressão em área rural, sem elementos de interesse federal.', observed='Alerta hipotético; atribuição estadual indicada.', area='8',
 recipient='SEMAS-PA / órgão ambiental estadual', decision='Avaliar fiscalização', request='SEMAS-PA: avaliar o alerta e as providências cabíveis (LC 140/2011).', decisionWhy='Sem fundamento federal; competência estadual a confirmar.',
 returnType='Solicitação de complemento', returnBy='SEMAS-PA (simulado)', answer='Pedido simulado de complemento: data da imagem.', pending='Enviar data e fonte da imagem.')))
F.append((5, 4, base(5, 'CAR-ALT-2026-008', issues=['env'], envScope='municipal', question='O órgão ambiental municipal tem atribuição para o fato hipotético?',
 description='Cenário fictício de intervenção de pequeno impacto local.', observed='Fato hipotético de impacto local; atribuição municipal indicada.', recipient='Órgão ambiental municipal — confirmar atribuição',
 decision='Solicitar esclarecimento', request='Órgão municipal: informar competência e eventual licença/autorização.', decisionWhy='Impacto local hipotético; confirmar atribuição.')))
F.append((6, 4, base(6, 'CAR-ALT-2026-009', issues=['land'], question='Qual o domínio e o órgão fundiário competente para a área do imóvel fictício?',
 description='Cenário fictício: dúvida sobre limite/domínio fundiário.', observed='Divergência hipotética de limites entre cadastro e documento fundiário.', recipient='Órgão fundiário competente — a identificar',
 decision='Solicitar esclarecimento', request='Órgão fundiário: informar domínio e regime da área.', decisionWhy='O CAR não define domínio; consulta ao órgão fundiário.')))
F.append((7, 5, base(7, 'CAR-ALT-2026-010', issues=['uc'], question='O imóvel fictício incide em unidade de conservação e qual o regime aplicável?',
 description='Cenário fictício: coincidência com limite de UC hipotética.', observed='Coincidência geométrica hipotética com UC.', recipient='Gestor da unidade de conservação — a identificar',
 decision='Solicitar esclarecimento', request='Gestor da UC: confirmar ato de criação, limites, regime e esfera de gestão.', decisionWhy='Regime depende do ato; consulta ao gestor.',
 returnType='Aguardando retorno', pending='Aguardar gestor da UC.')))
F.append((8, 4, base(8, 'CAR-ALT-2026-011', issues=['crime', 'env'], envScope='federal', federal='sim', urgent='sim', urgency='Cenário hipotético de ato em curso; exige avaliação imediata pelos canais legais.',
 basis='Cenário hipotético: documento fictício indica possível supressão não autorizada em área de interesse da União; verificar CF arts. 109 e 144, LC 140/2011 e Lei 9.605/1998.',
 question='A notícia hipotética demanda avaliação de atribuição federal?', description='Notícia fictícia de possível infração em área de interesse federal, com documentação adicional hipotética.',
 observed='Documento fictício indica possível supressão não autorizada; fato não confirmado.', hypothesis='Materialidade, autoria, autorização e competência precisam de exame.', priority='Urgente — avaliação humana',
 recipient='Polícia Federal — avaliação de atribuição\nIBAMA — avaliação de atribuição', decision='Remeter notícia à autoridade competente', request='PF: avaliar a notícia e a atribuição. IBAMA: avaliar fiscalização.',
 decisionWhy='Elementos hipotéticos adicionais além do cruzamento espacial; revisão humana obrigatória antes do envio.')))
reais = [(json.load(open(os.path.join(B, 'casos', f'real_{k}.json')))['data'], k) for k in 'AC']
reais[1][0]['decision'] = 'Complementar documentação'
allc = [(None, 4, reais[0][0]), (None, 4, reais[1][0])] + F
n = 0
for _, etapa, f in allc:
    cd = f['carId'] if f['carId'].startswith('PA-') and len(f['carId']) == 44 else f['carId'].split()[0]
    raw = json.dumps(f, ensure_ascii=False, sort_keys=True); sha = hashlib.sha256(raw.encode()).hexdigest(); now = datetime.datetime.now().isoformat(timespec='seconds')
    c.execute('INSERT OR REPLACE INTO ocorrencias VALUES(?,?,?,?,?,?,?,?)', (f['id'], cd, etapa, f.get('decision', ''), raw, sha, now, now)); n += 1
    core.audit(c, 'sistema', 'seed_casos', {'id': f['id'], 'cod_imovel': cd, 'sha256': sha})
# pessoas fictícias para alguns imóveis fictícios
NOMES = [('Paulo Roberto Cenário Gomes', '666.777.888-00', 3), ('Luciana Maria Hipótese Prado', '777.888.999-00', 8), ('Roberto Carlos Fictício Neves', '888.999.000-00', 5)]
for nome, cpf, i in NOMES:
    assert not core.cpf_valid(cpf)
    c.execute('INSERT OR IGNORE INTO pessoas(nome,nome_norm,cpf_hash,cpf_mask,ficticio,fonte) VALUES(?,?,?,?,1,?)', (nome, core.norm(nome), core.cpf_hash(cpf), core.cpf_mask(cpf), 'DADO FICTÍCIO de demonstração'))
    pid = c.execute('SELECT id FROM pessoas WHERE cpf_hash=?', (core.cpf_hash(cpf),)).fetchone()['id']
    c.execute('INSERT OR IGNORE INTO vinculos VALUES(?,?,?,?)', (cod(i), pid, 'declarante (fictício)', 'fictício'))
c.commit(); print(n, 'ocorrências cadastradas;', len(spots), 'imóveis fictícios')
