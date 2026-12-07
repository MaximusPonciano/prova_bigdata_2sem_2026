# Relatório de Uso de IA

Este documento registra os usos relevantes de assistentes de IA ao longo do desenvolvimento da prova final de Big Data (MercadoFacil). Cada entrada documenta data, ferramenta e modelo, etapa da prova, consulta realizada, resumo da resposta, análise crítica (o que foi aproveitado, o que foi descartado e por quê), método de validação e referência ao registro em `docs/ia/`.

Os registros acompanham a linha do tempo de commits do repositório e são atualizados ao encerramento de cada fase.

## Registro de interações

### 1. Revisão técnica do planejamento e do diagrama de arquitetura (Fase 1)

- **Data:** 07/12/2026 (12:04)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Neon)
- **Etapa da prova:** Fase 1 — Planejamento (`docs/planejamento.md` e `docs/img/arquitetura.excalidraw`)
- **Pergunta feita:**
  > Revisa o `docs/planejamento.md` e o meu `docs/img/arquitetura.excalidraw` frente aos contratos da prova. quero melhorar a minha própria estrutura mantendo as 3 colunas origem, local/nuvem e consumo, separando o que roda no container offline do que roda no host e na AWS. Não precisa gerar PNG por script, eu exporto direto no Excalidraw.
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
  > O diagrama e o texto ficaram com cara de IA. refaz o layout aplicando agrupamento por espaço e escala de espaçamento de `make-interfaces-feel-better`.
  > Enxuga a redação de `docs/planejamento.md` tirando linguagem artificial (`anti-ai-slop-writing`, `no-ai-slop`, `humanizer`) e aplica um sistema visual técnico com paleta semântica e grid de 8px (`ui-ux-pro-max-skill`) no `arquitetura.excalidraw`.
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
  > Faz uma auditoria completa do que já existe no repositório frente aos requisitos das Partes A, B e C e monta um plano em fases priorizando fechar a Parte A e os 70% locais da Parte B.
  > Monta a base Linux reprodutível no `Dockerfile` (`python:3.10-slim` + JDK 17 + `requirements.txt` exatos) com `.dockerignore`, `.gitattributes` travando `LF` e `run.sh` independente de `pwd`, e já valida tudo dentro do container com `--network none -w /tmp`.
  > Audita tudo o que foi feito na Fase 2 contra o enunciado, corrige eventuais brechas de argumento no `run.sh` e valida `JAVA_HOME` nos testes antes de seguirmos.
- **Resumo da resposta:** Auditou o repositório, normalizou `Arquitetura.png` para `arquitetura.png` no fechamento da Fase 1, orientou habilitar o WSL2 (`VirtualMachinePlatform` + `Microsoft-Windows-Subsystem-Linux`) e validou OpenJDK `17.0.21.1` e Docker Engine `29.10.1 (linux)`. Criou `Dockerfile` (`python:3.10-slim-bookworm` + `openjdk-17-jre-headless` + `requirements.txt`), `.dockerignore`, `.gitattributes`, `run.sh` (em `LF`, independente de `pwd`, aceitando `--flag valor` e `--flag=valor`), o pacote base `src/mercadofacil/` (`cli.py` e `io_utils.py`), `tests/test_ambiente_cli.py` e a seção de ambiente em `docs/DECISOES.md`. No teste offline em `--network none`, o PySpark falhou com `UnknownHostException`, corrigido fixando `SPARK_LOCAL_IP=127.0.0.1` no `Dockerfile` e no `run.sh`.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* correção do case sensitivity em `arquitetura.png`, plano em 6 fases priorizando a Parte A e os 70% locais da Parte B antes da sessão AWS de 4h, imagem `python:3.10-slim-bookworm`, `.gitattributes` para travar `LF`, suporte a `--flag=valor` em `run.sh` e correção de `SPARK_LOCAL_IP=127.0.0.1` com teste automatizado do PySpark offline e de `JAVA_HOME`.
  - *Descartei:* o primeiro rascunho mais formal do relatório de uso de IA, ajustando manualmente o tom para ficar mais direto.
- **Como validei:** Checagem de bytes `LF` em Python, `docker build -t mercadofacil-prova .` (imagem de 1,81 GB), inspeção interna da imagem (`ls -la /app`, `printenv`) e execução de `docker run --rm --network none -w /tmp mercadofacil-prova pytest /app/tests -v` com 13/13 testes verdes.
- **Registro da conversa:** [docs/ia/sessao-01-planejamento-arquitetura.md](ia/sessao-01-planejamento-arquitetura.md) (Turnos 7 a 9), [docs/ia/plano-de-acao-detalhado.md](ia/plano-de-acao-detalhado.md) e [docs/ia/sessao-02-ambiente-docker.md](ia/sessao-02-ambiente-docker.md)

### 4. Implementação, testes e auditoria dos 11 estágios da Parte A (Fase 3)

- **Data:** 07/12/2026 (13:54 a 14:06)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Neon)
- **Etapa da prova:** Fase 3 — Parte A (`src/mercadofacil/*.py`, `tests/test_bloco1.py`, `tests/test_bloco2_spark.py`, `tests/test_bloco3_api.py`, `docs/api.md` e 11 entradas em `docs/DECISOES.md`)
- **Perguntas feitas:**
  > Implementa os 11 estágios da Parte A em 3 blocos (`wordcount/nosql/ml/nlp` -> `stream/rdd/sql` -> `dw/viz/pipeline/api`) respeitando o paradigma exigido em cada tema, consolidação de `part-*` em arquivo único, prova *round-trip* de `nosql`, API somente leitura concorrente e testes completos offline no Docker; depois faz uma auditoria completa e aguarda minha aprovação antes do commit.
- **Resumo da resposta:** Implementou os 11 estágios da Parte A respeitando os requisitos de competência (MapReduce explícito, Structured Streaming, modelo documental com *round-trip* provado via `hypothesis`, PySpark RDD puro, Spark SQL com consolidação de `part-*`, `DecisionTreeClassifier` sem `event_type_idx`, classificador léxico, DW, Viz, Pipeline integrado e API HTTP concorrente em `ThreadingHTTPServer`). Corrigiu um erro de `PRINTF` sobre `Decimal` no Spark SQL detectado na primeira execução dos testes, executou a bateria ponta a ponta dos 11 estágios via `/app/run.sh` em `--network none -w /tmp`, escreveu `docs/api.md` com exemplos reais e preencheu as 11 decisões da Parte A em `docs/DECISOES.md`.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* uso de `Decimal` em `rdd`, `sql`, `dw` e `viz` para evitar drift de centavos, reutilização de uma única `SparkSession` no `pipeline`, prova formal de *round-trip* em `nosql` com `hypothesis`, teste concorrente da `api` com 8 threads e validação real ponta a ponta via `/app/run.sh` offline.
  - *Descartei:* tentativa inicial de passar `DECIMAL` direto para `PRINTF('%.2f', ...)` no Spark SQL (que gerou `IllegalFormatConversionException`), substituindo por `CAST(SUM(CAST(e.price AS DECIMAL(18, 2))) AS DOUBLE)`.
- **Como validei:** `docker build -t mercadofacil-prova .`, `docker run --rm --network none -w /tmp mercadofacil-prova pytest /app/tests -v` (28/28 passando em 29,07s), execução isolada dos 11 estágios via `/app/run.sh` (incluindo `/health` em `111,1 ms`, os 5 endpoints e erros `404`/`405`) e auditoria de `CRLF=0`, arquivos únicos (zero `part-*`) e arquivos intocáveis sem alteração.
- **Registro da conversa:** [docs/ia/sessao-03-parte-a-estagios.md](ia/sessao-03-parte-a-estagios.md)

### 5. Base local da Parte B: Terraform 5.31.0, Job Medalhão e testes offline (Fase 4A)

- **Data:** 07/12/2026 (14:18 a 14:40)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Neon)
- **Etapa da prova:** Fase 4A — Parte B Base Local (`aws-lab/infra/*.tf`, `aws-lab/job/etl_mercadofacil.py`, `aws-lab/REGRAS_SILVER.md`, `aws-lab/scripts/*.sh` e `tests/test_aws_job_local.py`)
- **Perguntas feitas:**
  > Confirma se consigo implementar e validar os 70% locais da Parte B sem abrir a sessão do AWS Academy Learner Lab ainda.
  > Implementa a base local da Parte B: Terraform fixado em `hashicorp/aws 5.31.0` (`us-east-1`, `LabRole` por ARN, zero criação de IAM e contorno para a SCP de `aws_s3_bucket`), job PySpark Medalhão (`raw` -> `silver` + `quarentena` com motivo -> `gold` com `receita_por_categoria`, 2ª tabela de negócio e par físico para o Athena) compatível com Glue 4.0 e Docker local, `REGRAS_SILVER.md`, scripts em `LF` e testes injetando registros inválidos no container.
  > Faz um review técnico rigoroso da infraestrutura, do job e dos scripts antes do commit e aplica qualquer ajuste preventivo.
- **Resumo da resposta:** Confirmou que os 70% locais da Parte B podem ser implementados e validados antes de abrir a sessão de 4 horas do Learner Lab. Criou o Terraform fixado em `hashicorp/aws = 5.31.0` (`us-east-1`, `LabRole` por ARN, zero IAM, bucket S3 privado via `aws_cloudformation_stack` com esvaziamento automático via `terraform_data` no `destroy`, Glue Database, Glue Job 4.0 e Glue Crawler com 4 alvos na `gold/`), o job PySpark `etl_mercadofacil.py` compatível com Spark 3.3 e 3.5.1 (sem `awsglue`, com `parse_known_args()` para aceitar flags do Glue), `aws-lab/REGRAS_SILVER.md`, 5 scripts operacionais em `LF` e `tests/test_aws_job_local.py`.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* leitura inicial de `events.jsonl` em `STRING` com `_corrupt_record` (para distinguir `tipo_invalido` de `campo_obrigatorio_nulo`), `trim(event_id)` antes da deduplicação, `--shuffle-partitions 16` + `repartition("ano_mes").partitionBy("ano_mes")` na tabela `eventos_por_mes`, `var.bucket_name` direto nos locais do Terraform (evitando erro `Invalid index` no `terraform plan`), remoção de `OwnershipControls` redundante no CloudFormation, parametrização do mês em `consultar_athena.sh` e teste automatizado injetando os 6 casos de quarentena e cruzando `gold/receita_por_categoria` contra o estágio `sql` da Parte A.
  - *Descartei:* indexação direta de `aws_cloudformation_stack.outputs["BucketName"]` durante o `plan` e filtro fixo `2024-06` em `consultar_athena.sh` (que ficaria vazio no smoke test de 50 mil eventos).
- **Como validei:** `terraform fmt -check`, `terraform init -backend=false` (`v5.31.0`), `terraform validate` (`Success!`), verificação de zero recursos `aws_iam_*`/`aws_s3_bucket` e `CRLF=False` em todos os arquivos, `docker run --rm --network none -w /tmp mercadofacil-prova pytest /app/tests -v` (30/30 passando em 45,42s) e execução direta via CLI de `etl_mercadofacil.py` no container offline.
- **Registro da conversa:** [docs/ia/sessao-04-parte-b-base-local.md](ia/sessao-04-parte-b-base-local.md)

### 6. Execução real no AWS Academy Learner Lab, evidências e `nuvem.md` (Fase 4B)

- **Data:** 07/12/2026 (15:06 a 15:46)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Neon)
- **Etapa da prova:** Fase 4B — AWS Learner Lab (`aws-lab/infra/versions.tf`, `aws-lab/job/etl_mercadofacil.py`, `aws-lab/evidencias/01..06.png`, `aws-lab/nuvem.md` e 6 decisões de Nuvem em `docs/DECISOES.md`)
- **Perguntas feitas:**
  > Adiciona nas regras do projeto a obrigação de rodar a bateria completa de regressão (build + `pytest` offline no Docker, `LF`, `terraform fmt/validate` e conferência dos intocáveis) sempre que implementar ou alterar algo.
  > Usando estas credenciais temporárias do AWS Academy Learner Lab (`us-east-1`), valida a identidade, provisiona a infra via Terraform, faz primeiro um smoke test com volume reduzido antes de subir os 5M de eventos, roda o Glue Job 4.0 até `SUCCEEDED` e o Crawler, executa as consultas comparativas no Athena, gera as 6 evidências mascarando conta/chaves com timestamp visível, executa `terraform destroy` limpo e documenta `aws-lab/nuvem.md` + as 6 decisões AWS.
- **Resumo da resposta:** Executou todo o ciclo na AWS (`us-east-1`, `voclabs`/`LabRole`): validou `caller-identity`, provisionou a infra via Terraform (`aws_cloudformation_stack` para o bucket privado + correção `s3_use_path_style = true` para evitar atraso de propagação DNS no `aws_s3_object`), fez smoke test de 50k (pegando e corrigindo o erro `SystemExit: 0` do runner do Glue 4.0), subiu os **5 milhões de eventos (`938,7 MiB`)** para `raw/`, rodou o Glue Job 4.0 até `SUCCEEDED` (`190s`, `380 DPU-s`, `2x G.1X`), executou o Crawler, mediu a comparação física no Athena (`2,808 MiB` sem partição vs. `0,224 MiB` particionado = **-92,01%**) e finalizou com esvaziamento + `terraform destroy` (`5 destroyed`). Gerou as 6 evidências mascaradas (`5568****8808`), escreveu `aws-lab/nuvem.md` (incluindo conta ponta a ponta para 1 TB/base e IAM mínimo) e preencheu as 6 decisões de Nuvem em `docs/DECISOES.md`.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* execução prévia do smoke test de 50k (que evitou perder tempo nos 5M ao capturar `SystemExit: 0`), `s3_use_path_style = true` em `versions.tf`, mascaramento automático de conta/chaves nas 6 evidências, destruição imediata da infra ao fim da sessão e estimativa de custo ancorada nas medições reais (`380 DPU-s`, compressão `14,16%` e redução de `92,01%` no Athena).
  - *Descartei:* encerrar `etl_mercadofacil.py` com `raise SystemExit(0)` (incompatível com o runner do AWS Glue 4.0).
- **Como validei:** Inspeção visual das 6 evidências em `aws-lab/evidencias/` (confirmando timestamp, `us-east-1` e conta mascarada), conferência de `Destroy complete!`, `terraform fmt -check`, `terraform validate`, `docker build` + `pytest /app/tests -v` (30/30 passando offline) e `git status` confirmando zero credenciais, zero `terraform.tfvars`, zero `*.tfstate*` e zero `aws-lab/data/` rastreados.
- **Registro da conversa:** [docs/ia/sessao-05-parte-b-aws-lab.md](ia/sessao-05-parte-b-aws-lab.md)

### 7. Documentação analítica, modelo dimensional, visualização e revisão final (Fase 5)

- **Data:** 07/12/2026 (15:52 a 16:00)
- **Ferramenta e modelo:** Antigravity (Gemini 4 Hydrogen)
- **Etapa da prova:** Fase 5 — Parte C (`docs/fundamentos.md`, `docs/modelo-dimensional.md/.sql`, `docs/visualizacao.md` + 2 PNGs, `docs/analise.md` e revisão pós-implementação em `docs/planejamento.md`)
- **Perguntas feitas:**
  > Antes de aprovar os commits da Parte B, faz o code review completo (segurança, sintaxe bash, Terraform, job e consistência dos números) e só depois cria os commits em Conventional Commits.
  > Fecha a Parte C produzindo `docs/fundamentos.md` (com números reais, LGPD e a conta completa de blocos HDFS 128 MB + replicação 3), `docs/modelo-dimensional.md` e `.sql` separados, 2 gráficos PNG reais em `docs/visualizacao.md`, `docs/analise.md` comparando amostra vs. 5M (incluindo baseline do ML, *data leakage* e `sentiment` vs. `rating`) e atualiza a seção 5.2 de `docs/planejamento.md` com o que mudou na prática.
  > Revisa `docs/USO_DE_IA.md` para que o registro reflita fielmente as instruções técnicas, restrições e validações que eu conduzi em cada fase.
- **Resumo da resposta:** Concluiu o code review da Parte B e commitou a Fase 4 (`ee283ef..a89dfd6`). Para a Parte C, rodou medições comparativas reais sobre `5.000.000` de eventos no container (revelando que em escala a `DecisionTreeClassifier` cai para `0.8112` por *overfitting*, abaixo da baseline majoritária `0.9000`), escreveu `docs/fundamentos.md` (incluindo conta completa de blocos HDFS de `128 MiB` e replicação `3`), `docs/modelo-dimensional.md` + `docs/modelo-dimensional.sql`, gerou 2 gráficos PNG em `docs/img/` documentados em `docs/visualizacao.md`, escreveu `docs/analise.md` e atualizou a seção `5.2` de `docs/planejamento.md`.
- **O que aproveitei, o que descartei e por quê:**
  - *Aproveitei:* descoberta empírica da queda de acurácia do modelo ML em escala (`0.8112` vs. `0.9000` da baseline) para embasar a crítica em `docs/analise.md`, conta dupla (binária `128 MiB` = 5 blocos e decimal = 6 blocos) na seção HDFS de `fundamentos.md`, esquema estrela completo com DDL e consulta SQL separada em `.sql`, e gráficos gerados em PNG a partir de resultados medidos.
  - *Descartei:* nenhuma sugestão descartada nesta fase; todos os gráficos e números foram conferidos diretamente contra os logs reais da Parte A e do Athena.
- **Como validei:** Inspeção visual dos 2 PNGs gerados (`docs/img/grafico_*.png`), conferência contra o checklist completo de `.agents/skills/revisao-documentacao/SKILL.md`, checagem de `LF` e bateria completa de regressão (`docker build`, `30/30` testes `pytest` offline, `terraform fmt`/`validate` e `git diff` vazio nos intocáveis).
- **Registro da conversa:** [docs/ia/sessao-06-parte-c-documentacao.md](ia/sessao-06-parte-c-documentacao.md)


## Reflexão final (atualizada a cada fase)

- **Onde a IA ajudou:** acelerou a verificação cruzada de detalhes críticos do enunciado (versões de `requirements.txt`, `Arquitetura.png` vs. `arquitetura.png`, `UnknownHostException` do PySpark sob `--network none`, `PRINTF` de `Decimal` no Spark SQL, contorno da SCP do Learner Lab via CloudFormation, `s3_use_path_style`, `SystemExit: 0` no Glue 4.0 e medição do *overfitting* da árvore em 5M), além de estruturar os testes automatizados, o esquema estrela e a conta de custos extrapolada a partir de dados reais.
- **Onde a IA errou ou precisou de correção:** na primeira iteração produziu um diagrama carregado demais, esqueceu `SPARK_LOCAL_IP=127.0.0.1` no primeiro `Dockerfile`, usou `PRINTF('%.2f', DECIMAL)` no `sql.py` e deixou `raise SystemExit(0)` no `etl_mercadofacil.py` — erros capturados cedo pelos testes offline e pelo smoke test de 50k na AWS.
- **O que eu aprendi:** validar sempre no ambiente real de execução (container `--network none -w /tmp` na Parte A; smoke test reduzido antes dos 5M e `terraform destroy` imediato na Parte B), isolar segredos/estado fora do Git e confrontar modelos analíticos contra baselines e dados em escala antes de concluir qualquer análise.
