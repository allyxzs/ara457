<p align="center">
  <img src="assets/demo.gif" alt="ARA 457 Espelho em ação: sala de espelhos com molduras ovais douradas para dev, staging e prod, brilho atravessando os vidros e rachadura onde o reflexo diverge" width="820">
</p>

<p align="center">
  <img src="assets/logo.svg" alt="Logo do ARA 457 Espelho" width="180">
</p>

<h1 align="center">ARA 457 · Espelho</h1>

<p align="center"><em>Três ambientes, um só reflexo.</em></p>

O **Espelho** é um detector **local** de ambientes divergentes. Ele compara
as configurações de dev, staging e produção — arquivos `.env`, JSON, INI ou
YAML simples que já estão na sua máquina — e mostra onde os reflexos não
batem: chave faltando num ambiente, valor diferente, valor vazio, placeholder
esquecido (`changeme`, `TODO`, `<sua-chave>`) e até segredo repetido entre
dev e produção.

E o ponto central: **nenhum valor é exibido**. O relatório traz só nomes de
chaves, estados (presente/ausente/vazia), tipos inferidos e um hash curto de
cada valor (`#a5a681b0`). Hash igual, valor igual — sem colar segredo em
terminal, log, issue ou print.

Sem rede, sem conta, sem nuvem: as configurações nunca saem da máquina.

![Interface do Espelho: sala de espelhos com três molduras ovais](assets/print.png)

## O que ele faz

- **Compara 2 a 8 ambientes** de uma vez, a partir de arquivos locais
  (`.env`, `.env.staging`, `.env.production`, JSON aninhado, INI com seções,
  YAML simples) — formatos diferentes podem se comparar entre si.
- **Classifica cada chave** numa de sete situações, da pior para a melhor:
  faltando em algum ambiente, segredo repetido entre ambientes, valor
  placeholder, vazia em algum ambiente, divergente, diferença esperada e
  alinhada.
- **Diferenças esperadas**: URL, host e `APP_ENV` devem mesmo mudar entre
  ambientes. Marque com `--esperado DATABASE_URL,PUBLIC_URL` e elas deixam
  de contar como problema. `--ignorar CHAVE` tira a chave da comparação.
- **Índice de reflexo**: percentual de chaves sem problema (alinhadas +
  diferenças esperadas), para acompanhar a convergência dos ambientes.
- **Tipos inferidos** (booleano, inteiro, decimal, URL, texto) com aviso
  quando a mesma chave muda de tipo entre ambientes — `PORT=3000` num lado
  e `PORT=trinta` no outro.
- **Avisos de leitura sem vazar conteúdo**: linha sem `=`, chave duplicada
  (vale a última) — sempre por número de linha e nome, nunca pelo conteúdo.
- **Interface web em forma de sala de espelhos**: três molduras ovais
  douradas sobre parede verde-escura, brilho que atravessa o vidro ao passar
  o mouse, piso de tábuas com o título refletido e tabela de reflexos com
  hashes. Sem CDN, sem fonte externa.
- **Código de saída para CI local**: `scan` sai com `1` se houver
  divergência, `0` se estiver tudo alinhado, `2` para entrada inválida
  (`--sem-falhar` força `0`).

## Como rodar

Requer apenas **Python 3.10+** (biblioteca padrão). Nada para instalar.

```bash
# demonstração com o exemplo embutido (dev × staging × prod, sintético)
./bin/ara457 demo
./bin/ara457 demo --json

# comparando os arquivos do seu projeto (nomes inferidos do arquivo)
./bin/ara457 scan .env .env.staging .env.production

# nomeando cada ambiente explicitamente
./bin/ara457 scan dev=config/dev.env staging=config/staging.env prod=config/prod.json

# uma pasta inteira: procura .env, .env.* e *.env (ignora .example)
./bin/ara457 scan ./config

# diferenças esperadas e chaves ignoradas
./bin/ara457 scan .env .env.production \
  --esperado APP_ENV,DATABASE_URL,PUBLIC_URL --ignorar LEGACY_MODE

# relatório em JSON para outra ferramenta local
./bin/ara457 scan .env .env.production --json --sem-falhar

# sala de espelhos (somente 127.0.0.1)
./bin/ara457 serve            # http://127.0.0.1:4570

# gráfico SVG das situações do exemplo
./bin/ara457 grafico          # assets/grafico.svg

./bin/ara457 help
```

Também há atalhos no `Makefile`: `make demo`, `make test`, `make serve`,
`make grafico`, `make assets`, `make check`.

Os arquivos de [`exemplo/`](exemplo/) (`dev.env`, `staging.env`, `prod.env`)
são exatamente o exemplo embutido — dá para rodar
`./bin/ara457 scan exemplo/dev.env exemplo/staging.env exemplo/prod.env
--esperado APP_ENV,DATABASE_URL,PUBLIC_URL` e ver o mesmo relatório da demo
(16 chaves, 11 problemas, índice de reflexo de 31,2%).

### API JSON (local)

| Rota | Método | O que devolve |
|---|---|---|
| `/` | GET | sala de espelhos (interface) |
| `/api/saude` | GET | `{"ok": true, "app": "ara457-espelho", "versao": …}` |
| `/api/exemplo` | GET | relatório do exemplo determinístico |
| `/api/grafico.svg` | GET | gráfico SVG do exemplo |
| `/api/comparar` | POST | relatório da comparação pedida |

`POST /api/comparar` recebe
`{"ambientes": {"dev": "A=1\n…", "prod": "A=2\n…"}, "esperadas": ["HOST"], "ignorar": []}`
e devolve ambientes, resumo (total, contagem por situação, problemas, índice
de reflexo), reflexos por chave (situação, sensibilidade, estado/hash/tipo
por ambiente), avisos e chaves ignoradas. Erros: **400** entrada inválida,
**404** rota desconhecida, **405** método errado. A resposta nunca contém
valores de configuração.

## Gráfico

![Gráfico de chaves por situação no exemplo](assets/grafico.svg)

O gráfico é gerado pelo próprio código (`./bin/ara457 grafico`) a partir do
exemplo determinístico e conferido byte a byte nos testes e no CI.

## Privacidade

- **100% local**: sem rede, sem telemetria, sem conta. O servidor escuta
  somente em `127.0.0.1:4570` — não há opção para expor na rede.
- **Valores nunca aparecem**: nem no terminal, nem no JSON, nem na
  interface, nem nos avisos de leitura, nem no gráfico. Só nomes de chaves,
  estados, tipos e hashes curtos (8 hex do SHA-256).
- **Nada é gravado**: o `scan` só lê os arquivos que você apontar; o único
  arquivo que o Espelho escreve é o SVG quando você pede `grafico`.
- Os valores do exemplo embutido e de `exemplo/` são sintéticos.

## Limitações

- O hash curto permite confirmar se dois valores são iguais, mas, como todo
  hash de valor de baixa entropia, um hash de senha fraca pode ser testado
  contra dicionários por quem tiver o relatório. Trate o relatório como
  documento interno, não como algo para publicar.
- A leitura de YAML é propositalmente simples (pares `chave: valor` com
  aninhamento por indentação; listas e âncoras ficam de fora e viram aviso).
  JSON precisa ser um objeto; listas viram um valor único compacto.
- Chaves são normalizadas para maiúsculas (`database_url` e `DATABASE_URL`
  são a mesma chave) e `-` vira `_`. Ambientes sensíveis a caixa podem
  precisar de atenção manual.
- A detecção de placeholder e de chave sensível é heurística (nomes como
  `SECRET`, `TOKEN`, `PASSWORD`, `API_KEY`; valores como `changeme`,
  `TODO`, `<…>`). Ela aponta suspeitas, não certezas.
- Diferença divergente nem sempre é erro: segredos **devem** diferir entre
  ambientes. Use `--esperado` para registrar o que é intencional.
- Tetos de segurança: 1 MB por arquivo, 5.000 chaves por ambiente, 8
  ambientes por comparação, 1 MB de corpo na API.

## Estrutura

```
bin/ara457            lançador (sem instalar nada)
src/espelho/
  core.py             leitores (.env/JSON/INI/YAML), comparação, exemplo
  report.py           relatório em texto e gráfico SVG
  web.py              sala de espelhos (HTML/CSS/JS embutidos, sem CDN)
  server.py           servidor local 127.0.0.1:4570 e API JSON
  cli.py              demo / scan / serve / grafico / help
exemplo/              dev.env, staging.env, prod.env (o exemplo embutido)
tests/test_espelho.py testes (unittest)
tools/make_assets.py  gera print.png e demo.gif (820×460, PIL)
assets/               demo.gif, print.png, logo.svg, grafico.svg
```

## Testes

```bash
make test
```

A suíte cobre os quatro leitores, as sete situações, privacidade (nenhum
valor no JSON, no texto, no gráfico ou nos avisos), CLI e códigos de saída,
API JSON (200/400/404/405), gráfico byte a byte e assets em 820×460.

## Licença

MIT — veja [LICENSE](LICENSE). Projeto da família ARA, de
[allyxzs](https://github.com/allyxzs).
