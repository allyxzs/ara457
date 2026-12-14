# Changelog

## 1.0.0 — 2026-12-14

- Primeira olhada no espelho do ARA 457 Espelho: detector local de
  ambientes divergentes (dev × staging × prod) a partir de configs da
  própria máquina.
- Leitores de `.env`/`.properties`, JSON (aninhado achatado com ponto),
  INI (seções viram prefixo) e YAML simples; formatos diferentes comparam
  entre si. Nome do ambiente inferido do arquivo (`.env` → dev,
  `.env.production` → prod) ou explícito (`prod=caminho`), e varredura de
  pasta procurando `.env*` (ignorando `.example`).
- Sete situações por chave: faltando, segredo repetido entre ambientes,
  placeholder, vazia, divergente, diferença esperada (`--esperado`) e
  alinhada; `--ignorar` tira chaves da comparação. Índice de reflexo,
  tipos inferidos com aviso de mudança de tipo e avisos de leitura por
  linha, sem conteúdo.
- Privacidade por construção: nenhum valor aparece no terminal, no JSON,
  na interface, nos avisos ou no gráfico — só nomes, estados, tipos e
  hash curto (8 hex do SHA-256).
- CLI `demo`/`scan`/`serve`/`grafico`/`help`, com `scan` saindo `1` quando
  há divergência (CI local), `0` alinhado e `2` para entrada inválida.
- Sala de espelhos em 127.0.0.1:4570: três molduras ovais douradas,
  brilho no vidro, piso com o título refletido, sem CDN; API JSON com
  200/400/404/405.
- Exemplo embutido determinístico (16 chaves, 11 problemas, índice de
  reflexo de 31,2%), espelhado em `exemplo/*.env`, e gráfico SVG gerado
  pelo código e conferido byte a byte.
