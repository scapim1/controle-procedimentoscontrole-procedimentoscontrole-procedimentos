"""Cria PESSOAS FICTÍCIAS (CPFs de teste com dígitos verificadores inválidos) vinculadas a imóveis reais da camada.
Uso: python3 seed_demo.py   (após importar a camada SICAR)"""
import core
PESSOAS = [  # nome fictício, CPF fictício inválido, imóvel (sufixo do código), papel
 ('Maria Aparecida Teste Souza', '111.222.333-00', '5A2096F0', 'declarante (fictício)'),
 ('João Pedro Exemplo Lima', '222.333.444-00', 'B08340F6', 'declarante (fictício)'),
 ('Ana Beatriz Demonstração Rocha', '333.444.555-00', '32FD84627A934576B993A73AFEA4E99F', 'declarante (fictício)'),
 ('Carlos Eduardo Simulado Dias', '444.555.666-00', 'FAECEC76', 'declarante (fictício)'),
 ('Fernanda Cristina Modelo Alves', '555.666.777-00', '3E6A8201', 'declarante (fictício)'),
 ('Maria Aparecida Teste Souza', '111.222.333-00', 'FAECEC76', 'possuidor (fictício)'),  # mesma pessoa em 2 imóveis
]
c = core.db()
for nome, cpf, suf, papel in PESSOAS:
    assert not core.cpf_valid(cpf), 'CPF de demonstração deve ser inválido'
    r = c.execute('SELECT cod_imovel FROM imoveis WHERE cod_imovel LIKE ?', ('%' + suf,)).fetchone()
    if not r: print('imóvel não encontrado:', suf); continue
    h = core.cpf_hash(cpf)
    c.execute('INSERT OR IGNORE INTO pessoas(nome,nome_norm,cpf_hash,cpf_mask,ficticio,fonte) VALUES(?,?,?,?,1,?)', (nome, core.norm(nome), h, core.cpf_mask(cpf), 'DADO FICTÍCIO de demonstração'))
    pid = c.execute('SELECT id FROM pessoas WHERE cpf_hash=?', (h,)).fetchone()['id']
    c.execute('INSERT OR IGNORE INTO vinculos VALUES(?,?,?,?)', (r['cod_imovel'], pid, papel, 'fictício'))
core.audit(c, 'sistema', 'seed_demo', {'pessoas_ficticias': len(PESSOAS)}); c.commit(); print('pessoas fictícias vinculadas.')
