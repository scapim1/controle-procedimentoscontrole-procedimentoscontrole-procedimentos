# CAR Altamira · Registro e consulta (fase 1: uso local)

Aplicativo local que coloca em prática o protocolo de cooperação do produto técnico: banco pesquisável de cadastros do SICAR, vínculos pessoa–imóvel, mapa, sobreposições, ocorrências em 7 etapas com motor de regras e trilha de auditoria.

## Executar
```bash
pip install -r requirements.txt
python3 fetch_sicar.py 1500602 data/altamira.geojson          # camada pública do SICAR (Altamira)
python3 -c "import core; core.import_geojson('data/altamira.geojson')"   # importa e calcula sobreposições
python3 seed_demo.py                                           # pessoas FICTÍCIAS de demonstração
python3 server.py --usuario "Seu Nome"                         # http://127.0.0.1:8765
```

## O que faz
- **Busca** por código CAR, nome (parcial), CPF completo, situação, tipo, área mínima, sobreposição e **área visível no mapa**.
- **Mapa** vetorial (pan/zoom/clique) com sobreposições destacadas; ficha do imóvel com vínculos e interseções.
- **Pessoas**: consulta por nome ou CPF, com os imóveis vinculados.
- **Ocorrências**: as 7 etapas do protótipo (motor de regras), salvas no banco com SHA-256, pré-preenchidas a partir do imóvel.
- **Auditoria**: toda consulta e alteração é registrada em cadeia de hashes (detecta adulteração).
- **Importação**: registra o SHA-256 do arquivo importado e calcula interseções (> 1 ha, EPSG:6933, união por imóvel).

## Terras indígenas (Ituna/Itatá e demais)
O módulo calcula a interseção dos IRU não cancelados com a camada de terras indígenas da FUNAI (> 1 ha, EPSG:6933) e mostra: polígonos tracejados no mapa, filtro "só c/ terra indígena", filtro por território (ex.: Ituna/Itatá), tabela no Painel e a lista de territórios na ficha de cada imóvel.
1. No PowerShell, dentro de `app_car_altamira`: `powershell -ExecutionPolicy Bypass -File .\baixar_terras_indigenas.ps1` (baixa `data\tis_funai.geojson`).
2. No app, aba **Painel** → **Importar camada de terras indígenas** → escolha o arquivo. (Ou: `py import_ti.py data\tis_funai.geojson`.)
O banco entregue **não** traz a camada: ela deve vir da fonte oficial. A interseção é indício espacial; categoria, fase e ato do território devem ser confirmados com a FUNAI.

## Proteção de dados (LGPD) — decisões de projeto
- **CPF nunca é gravado em claro**: armazena-se HMAC-SHA256 (com chave local `data/pepper.key`) para busca exata; a tela mostra só a máscara `***.123.456-**`. Não há busca parcial por CPF.
- Busca por CPF **não grava o CPF** na auditoria (registra `<cpf>`).
- Servidor escuta apenas em `127.0.0.1`, com CSP restritiva e sem dependências externas (sem CDN/mapas online).
- A camada pública do SICAR **não contém titular**. Nomes e CPFs do `seed_demo.py` são **fictícios** (CPFs de teste com dígitos verificadores inválidos).
- `data/` (banco, chave, camadas) está no `.gitignore`: **não versionar** dados pessoais.

## Antes de usar dados reais (obrigatório)
1. Base legal e finalidade definidas (art. 7º/11 e art. 23 da LGPD; para persecução penal, LGPD Penal ainda em construção: observar a regulamentação vigente do órgão).
2. Fonte lícita dos nomes/CPFs (requisição, inquérito, convênio): o app **registra**, não coleta nem cruza por conta própria.
3. Disco criptografado (ou SQLCipher) e backup protegido; nunca expor a porta fora do localhost.
4. Parecer do encarregado de dados/TI do órgão.

## Fase 2 (servidor institucional) — roteiro
PostgreSQL/PostGIS; autenticação (gov.br/SSO) e perfis (analista, revisor, consulta); criptografia de campo (CPF/nome) e chaves em cofre; log de auditoria imutável; filas de retorno/prazo; importação periódica de PRODES/DETER, camadas FUNAI/UC e atualização de snapshots; relatórios em PDF.

## Limites
Protótipo acadêmico; regras do motor não validadas institucionalmente; sobreposição ≠ infração; situação ≠ validação.
