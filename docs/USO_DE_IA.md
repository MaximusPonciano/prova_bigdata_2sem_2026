# Relatório de Uso de IA

Este documento registra os usos relevantes de assistentes de IA ao longo do desenvolvimento da prova final de Big Data (MercadoFacil). Cada entrada documenta data, ferramenta e modelo, etapa da prova, consulta realizada, resumo da resposta, análise crítica (o que foi aproveitado, o que foi descartado e por quê), método de validação e referência ao registro em `docs/ia/`.

Os registros acompanham a linha do tempo de commits do repositório e são atualizados ao encerramento de cada fase.

## Registro de interações

### 1. Revisão técnica do planejamento e do diagrama de arquitetura (Fase 1)

- **Data:** 07/12/2026 (12:04)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Neon)
- **Etapa da prova:** Fase 1 — Planejamento (`docs/planejamento.md` e `docs/img/arquitetura.excalidraw`)
- **Pergunta feita:**
  > Me ajuda a revisar `docs/planejamento.md` e `docs/img/arquitetura.excalidraw` de acordo com os requisitos da prova. Não copia o diagrama de referência abaixo. E não precisa gerar a imagem PNG por script, eu exporto direto no Excalidraw.
- **Resumo da resposta:** Auditou a primeira versão de `planejamento.md` e `arquitetura.excalidraw` frente aos contratos do enunciado. Apontou lacunas específicas: ausência de `numpy==1.26.4` na lista de versões fixadas de `requirements.txt`, ambiguidade sobre a execução do `matplotlib` dentro ou fora do container Docker, falta de um bloco explícito de diretório de resultados alimentando a API local, o job `silver/gold` local tratado apenas como nota de rodapé na nuvem, abreviação incorreta `revenue_by_cat.csv` e estouro de texto na caixa de Terraform. Propôs correções mantendo o layout horizontal em 3 colunas.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* separação visual entre estágios independentes e cadeia `sql -> dw -> viz`, inclusão do diretório de resultados consumido pela API, bloco dedicado ao job `silver/gold` em modo local dentro do container, isolamento do `matplotlib` no host (fora da imagem Docker), inclusão de `numpy==1.26.4` na tabela de ferramentas e registro do risco de compatibilidade entre PySpark 3.5.1 (local) e Glue 4.0 (Spark 3.3).
  - *Descartei:* geração automatizada de `docs/img/arquitetura.png` via Pillow, optando pela exportação nativa no Excalidraw para preservar fidelidade visual e tipográfica.
- **Como validei:** Conferência direta contra o `README.md` e `requirements.txt`, além da abertura do `.excalidraw` no Excalidraw para validar cada bloco, seta e rótulo.
- **Registro da conversa:** [docs/ia/sessao-01-planejamento-arquitetura.md](ia/sessao-01-planejamento-arquitetura.md) (Turnos 1 e 2)

### 2. Refinamento visual do diagrama e revisão editorial do planejamento (Fase 1)

- **Data:** 07/12/2026 (12:39 a 12:50)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Neon)
- **Etapa da prova:** Fase 1 — Layout de `docs/img/arquitetura.excalidraw` e redação de `docs/planejamento.md`
- **Perguntas feitas:**
  > Ajusta o diagrama e o `docs/planejamento.md` com base nesses repos (`make-interfaces-feel-better`, `better-icons`, `anti-ai-slop-writing`, `no-ai-slop`, `superdesign-skill` e `humanizer`).
  > Agora aplica o `nextlevelbuilder/ui-ux-pro-max-skill` no layout do diagrama.
- **Resumo da resposta:** Diagnosticou os pontos que deixavam o material artificial (banner escuro no topo, cards sobrecarregados de texto, caixas aninhadas redundantes, paleta roxa genérica, excesso de travessões e negrito no Markdown). Reconstruiu o diagrama com agrupamento por espaço (escala 2x entre gaps), textos vinculados aos retângulos (`containerId`), grid de 8px, pareamento Sans + Monospace, paleta semântica de engenharia de dados com legenda compacta e reescreveu `docs/planejamento.md` com linguagem técnica mais objetiva.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* remoção do banner escuro e das caixas externas redundantes, adoção de textos curtos centralizados e vinculados aos retângulos, paleta semântica (azul técnico, âmbar, verde esmeralda e vermelho coral) com legenda de 4 chips, grid de 8px e limpeza estilística do `planejamento.md`.
  - *Descartei:* a versão intermediária de 121 elementos (2360px de largura) e o uso da paleta roxa para processamento Spark/Glue, adotando a versão final enxuta de 94 elementos.
- **Como validei:** Abertura no Excalidraw, exportação manual para `docs/img/arquitetura.png`, inspeção visual do PNG resultante e revisão do `git diff` de `docs/planejamento.md` para confirmar que todas as 7 seções e métricas da amostra permaneceram íntegras.
- **Registro da conversa:** [docs/ia/sessao-01-planejamento-arquitetura.md](ia/sessao-01-planejamento-arquitetura.md) (Turnos 3 a 6)

### 3. Plano de ação, configuração do Docker/WSL2 e construção da base offline (Fase 2)

- **Data:** 07/12/2026 (12:53 a 13:42)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Neon)
- **Etapa da prova:** Plano de ação geral, preparação do ambiente (Docker + JDK 17) e Fase 2 (`Dockerfile`, `.dockerignore`, `.gitattributes`, `run.sh`, `src/mercadofacil/`, `tests/test_ambiente_cli.py` e `docs/DECISOES.md`)
- **Perguntas feitas:**
  > Iniciar a Fase 2: construir a base Linux reprodutível exigida pela suíte automática.
  > Verifica a prova e o que foi implementado nessa Fase 2 e aplica os ajustes encontrados.
- **Resumo da resposta:** Auditou o repositório, normalizou `Arquitetura.png` para `arquitetura.png` no fechamento da Fase 1, orientou habilitar o WSL2 (`VirtualMachinePlatform` + `Microsoft-Windows-Subsystem-Linux`) e validou OpenJDK `17.0.21.1` e Docker Engine `29.10.1 (linux)`. Criou `Dockerfile` (`python:3.10-slim-bookworm` + `openjdk-17-jre-headless` + `requirements.txt`), `.dockerignore`, `.gitattributes`, `run.sh` (em `LF`, independente de `pwd`, aceitando `--flag valor` e `--flag=valor`), o pacote base `src/mercadofacil/` (`cli.py` e `io_utils.py`), `tests/test_ambiente_cli.py` e a seção de ambiente em `docs/DECISOES.md`. No teste offline em `--network none`, o PySpark falhou com `UnknownHostException`, corrigido fixando `SPARK_LOCAL_IP=127.0.0.1` no `Dockerfile` e no `run.sh`.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* correção do case sensitivity em `arquitetura.png`, plano em 6 fases priorizando a Parte A e os 70% locais da Parte B antes da sessão AWS de 4h, imagem `python:3.10-slim-bookworm`, `.gitattributes` para travar `LF`, suporte a `--flag=valor` em `run.sh` e correção de `SPARK_LOCAL_IP=127.0.0.1` com teste automatizado do PySpark offline e de `JAVA_HOME`.
  - *Descartei:* o primeiro rascunho mais formal do relatório de uso de IA, ajustando manualmente o tom para ficar mais direto.
- **Como validei:** Checagem de bytes `LF` em Python, `docker build -t mercadofacil-prova .` (imagem de 1,81 GB), inspeção interna da imagem (`ls -la /app`, `printenv`) e execução de `docker run --rm --network none -w /tmp mercadofacil-prova pytest /app/tests -v` com 13/13 testes verdes.
- **Registro da conversa:** [docs/ia/sessao-01-planejamento-arquitetura.md](ia/sessao-01-planejamento-arquitetura.md) (Turnos 7 a 9) e [docs/ia/sessao-02-ambiente-docker.md](ia/sessao-02-ambiente-docker.md)


## Reflexão final (atualizada a cada fase)

- **Onde a IA ajudou:** acelerou a verificação cruzada de detalhes críticos do enunciado (versões de `requirements.txt`, risco de divergência entre PySpark 3.5.1 e Glue 4.0, problema de maiúscula/minúscula em `Arquitetura.png` entre Windows e Linux e erro `UnknownHostException` do PySpark sob `--network none`), além de auxiliar na estruturação do plano em fases e dos testes de ambiente.
- **Onde a IA errou ou precisou de correção:** na primeira iteração produziu um diagrama carregado demais e inicialmente esqueceu `SPARK_LOCAL_IP=127.0.0.1` no `Dockerfile`, falha detectada ao rodar o teste real do PySpark em `--network none`.
- **O que eu aprendi:** manter o planejamento versionado antes do código, separar claramente as fronteiras de execução (container offline, host e nuvem AWS) e testar o container desde o início com `--network none` e `-w /tmp` para pegar problemas de portabilidade Windows -> Linux cedo.
