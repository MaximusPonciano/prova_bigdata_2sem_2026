# Plano de Ação — Prova Final de Big Data (MercadoFacil)

## 1. Diagnóstico Geral da Prova e Estado Atual

A nota final é composta por **Parte A (40% — Código)**, **Parte B (35% — Nuvem AWS)** e **Parte C (25% — Documentação)** (`Nota = A × 0,40 + B × 0,35 + C × 0,25`). Com base na auditoria realizada sobre o repositório prova_bigdata_2sem_2026 e nos checklists em `.agents/`, este é o retrato exato do que você já concluiu e do que falta executar.

### 1.1 Mapa das entregas e pesos (Fases 1 a 6)

| Fase | Área / Entregável | Peso na nota | Escopo resumido |
|---|---|---:|---|
| **Fase 1** | `docs/planejamento.md` + `docs/img/arquitetura.*` | 15% de C | 7 seções completas, `arquitetura.excalidraw` + `arquitetura.png` (minúsculo), commitado antes de qualquer código. |
| **Fase 2** | `Dockerfile`, `.dockerignore`, `.gitattributes`, `run.sh` e base CLI | Base de A | Imagem offline (`--network none`), Python 3.10 + JDK 17 + `requirements.txt`, `run.sh` em `LF` e `100755`, testes de CLI e decisão de ambiente. |
| **Fase 3** | Parte A — 11 estágios (`src/`) + `tests/` + `docs/api.md` | **40% total** | 3 blocos: `3.1` (`wordcount`, `nosql`, `ml`, `nlp`) → `3.2` (`stream`, `rdd`, `sql`) → `3.3` (`dw`, `viz`, `pipeline`, `api` + `docs/api.md`) + 11 entradas em `DECISOES.md`. |
| **Fase 4A** | Parte B — Base sem AWS (Terraform + Job + Local) | **70% de B (24,5% total)** | `aws-lab/infra/` (`aws` `5.31.0`, zero IAM, bucket via CloudFormation), `aws-lab/job/etl_mercadofacil.py` (rodando no Docker), `REGRAS_SILVER.md` e `aws-lab/scripts/`. |
| **Fase 4B** | Parte B — Sessão 4h AWS Learner Lab + Evidências + `nuvem.md` | **30% de B (10,5% total)** | `terraform apply`, smoke test → 5M eventos no S3, Glue `SUCCEEDED`, Crawler, comparação Athena, 6 prints mascarados com timestamp, `terraform destroy`, `aws-lab/nuvem.md` e 6 entradas em `DECISOES.md`. |
| **Fase 5** | Parte C — Documentação analítica e finalização | **85% de C** | `fundamentos.md` (com conta HDFS), `modelo-dimensional.md/.sql`, `visualizacao.md` (+ 2 PNGs), `analise.md`, revisão 5.2 de `planejamento.md`, fechamento de `DECISOES.md` e `USO_DE_IA.md` + `docs/ia/`. |
| **Fase 6** | Auditoria Final + PR (`entrega/<SEU_RA>.md`) | Obrigatório | Auditoria `checklist-entrega-pr` + branch `entrega-<SEU_RA>` a partir de `professor/master` com 1 único arquivo. |

### 1.2 Fluxo de dependências entre fases

```mermaid
flowchart LR
    F1["Fase 1: Planejamento e arquitetura.png"] --> F2["Fase 2: Docker e run.sh (LF / +x)"]
    F2 --> F3A["Fase 3.1: wordcount, nosql, ml, nlp"]
    F3A --> F3B["Fase 3.2: stream, rdd, sql"]
    F3B --> F3C["Fase 3.3: dw, viz, pipeline, api + api.md"]
    F3C --> F4A["Fase 4A: Parte B Base Local (70% de B)"]
    F4A --> F4B["Fase 4B: Sessao 4h AWS Learner Lab (30% de B)"]
    F4B --> F5["Fase 5: Parte C + DECISOES + USO_DE_IA"]
    F5 --> F6["Fase 6: Auditoria Final + PR entrega/RA.md"]
```

---

## 2. Pontos de Atenção do Projeto

> [!IMPORTANT]
> **Ordem temporal e portabilidade Windows → Linux:** `docs/planejamento.md` + `docs/img/arquitetura.png` (com `a` minúsculo) devem ser commitados antes de qualquer código; `run.sh` e os scripts `.sh` precisam ter quebra `LF` (`\n`) e permissão `100755` no Git; e o PySpark precisa rodar 100% offline no container (`--network none -w /tmp`).

> [!WARNING]
> **Estratégia da Parte B (Learner Lab — sessão de ~4h):** Para evitar perder a sessão de 4 horas com erros de sintaxe ou permissões, construir e validar **100% da Parte A (Fase 3)** e **100% da base local da Parte B (Fase 4A — 70% de B)** antes de abrir a sessão da AWS (Fase 4B).

---

## 3. Open Questions (para as Fases 4 e 6)

1. **Acesso ao AWS Academy Learner Lab:** sua conta do Learner Lab já está ativa para quando chegarmos à Fase 4B?
2. **RA e nome do bucket S3:** qual é o seu **RA** (para `entrega/<SEU_RA>.md` e sugestão de bucket, ex.: `mercadofacil-datalake-<ra>`)?
3. **Escolhas da Parte B:** confirma manter `aws_cloudformation_stack` para o bucket S3 privado + camada `gold/` com `receita_por_categoria`, `funil_categoria_mes` e o par físico `eventos_sem_particao` vs. `eventos_por_mes` no Athena?

---

## 4. Proposed Changes

### Fase 1 — Fechamento do Planejamento (antes do código)
Garantir coerência exata de nomes de arquivo e commitar o marco de planejamento antes de qualquer código.

#### [RENAME] `docs/img/Arquitetura.png` -> `docs/img/arquitetura.png`
- Normalizar o nome em minúsculas (`git mv` em duas etapas no Windows se necessário) para casar com `![...](img/arquitetura.png)` em `docs/planejamento.md`.

#### [COMMIT] Marco da Fase 1
- Commitar `docs/planejamento.md`, `docs/img/arquitetura.excalidraw` e `docs/img/arquitetura.png` com mensagem imperativa em português (ex.: `Refina planejamento e diagrama de arquitetura`) e enviar ao fork (`git push`).

---

### Fase 2 — Ambiente Reprodutível (`Dockerfile`, `.dockerignore` e `run.sh`)
Construir a base Linux reprodutível exigida pela suíte automática (`--network none` e independente de `pwd`).

#### [NEW] `Dockerfile`
- Base: `python:3.10-slim`.
- Instalar `openjdk-17-jre-headless` (e `procps` para utilitários do Spark) com `JAVA_HOME` configurado.
- Copiar `requirements.txt` e instalar exatamente as versões fixadas (`pip install --no-cache-dir -r requirements.txt`).
- `COPY` seletivo apenas de `run.sh`, `src/`, `tests/`, `gerar_dados.py`, `data/amostra/` e `aws-lab/job/` — nunca copiar `.agents/`, `.git/` nem `aws-lab/data/`.
- Aplicar `chmod +x /app/run.sh`.

#### [NEW] `.dockerignore`
- Bloquear explicitamente `.agents/`, `.git/`, `aws-lab/data/`, `aws-lab/evidencias/`, `.pytest_cache/`, `__pycache__/`, `*.tfstate*`, `*.tfvars`, `.terraform/`.

#### [NEW] `run.sh`
- Quebra de linha estritamente `LF` (`\n`), shebang `#!/usr/bin/env bash`, `set -euo pipefail`.
- Descobrir raiz do repositório via `REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"` para funcionar de qualquer `pwd` (ex.: `-w /tmp`).
- Validar os 11 estágios (`wordcount`, `stream`, `nosql`, `rdd`, `sql`, `ml`, `nlp`, `dw`, `viz`, `pipeline`, `api`), existência de `--input`, presença de `--output` (exceto `api`, que aceita `--port`, padrão `8000`) e retornar `0` em sucesso ou `!= 0` em qualquer erro.
- Registrar bit executável no Git no Windows: `git update-index --chmod=+x run.sh` (`100755`).

#### [MODIFY] `docs/DECISOES.md`
- Remover texto de instruções/exemplo do template e adicionar a entrada completa da decisão de **Ambiente / `Dockerfile`** (com os 6 campos obrigatórios).

---

### Fase 3 — Parte A: 11 Estágios + Testes Automatizados (40% da nota)
Organização modular em `src/mercadofacil/` com Python 3.10+, PEP 8, `snake_case`, *type hints* em funções públicas e utilitários comuns de I/O (`encoding="utf-8"`, `newline="\n"`, formatação `f"{x:.2f}"`, JSON `sort_keys=True, ensure_ascii=False`, consolidação de saída `part-*` do Spark).

#### [NEW] `src/mercadofacil/__init__.py` e `src/mercadofacil/cli.py` e `src/mercadofacil/io_utils.py`
- Dispatcher Python chamado por `run.sh` + helpers de escrita CSV/JSON e consolidação atômica de `part-*` com remoção do diretório temporário.

#### Bloco 3.1 — Python / NoSQL / ML / NLP (Peso 6/20)
- #### [NEW] `src/mercadofacil/wordcount.py`
  - Paradigma MapReduce explícito (`mapper`, `shuffle_and_group`, `reducer`) sobre `titles.txt`; tokenização exata `str.split()` **case-sensitive**; ordenação `count` desc, `word` asc; saída CSV `word,count`.
- #### [NEW] `src/mercadofacil/nosql.py`
  - Coleção documental em memória indexada por `product_id` + agregação por `category`.
  - `parse_catalog` / `print_catalog` garantindo `product_id` -> `int`, `price` -> `float`, ordem de chaves `product_id, category, brand, price, title` e propriedade *round-trip* `parse(print(parse(x))) == parse(x)`. Saída JSON `{categoria: qtd}` com chaves ordenadas.
- #### [NEW] `src/mercadofacil/ml.py`
  - Leitura de `features.parquet` via `pandas`/`pyarrow`, seleção exata `["price", "price_ratio", "user_bucket"]` (excluindo `event_type_idx`), `train_test_split(..., test_size=0.3, random_state=42, shuffle=True)`, `DecisionTreeClassifier(random_state=42)`, saída JSON `{"accuracy": round(acc, 4)}`.
- #### [NEW] `src/mercadofacil/nlp.py`
  - Leitura de `reviews.jsonl`; `tokens = len(text.split())`; léxico exato (14 positivos / 9 negativos); classificação `pos`/`neg`/`neu`; ordenação `review_id` crescente; saída CSV `review_id,tokens,sentiment`.
- #### [NEW] `tests/test_bloco1.py`
  - Testes unitários de contrato + prova de propriedade *round-trip* de `nosql` usando `pytest` e `hypothesis`.

#### Bloco 3.2 — PySpark: Streaming, RDD e SQL (Peso 6/20)
- #### [NEW] `src/mercadofacil/spark_utils.py`
  - Factory de `SparkSession` local offline (`local[*]`, logs controlados, timezone UTC).
- #### [NEW] `src/mercadofacil/stream.py`
  - Consumo real em fluxo com **Spark Structured Streaming** (`readStream` sobre diretório temporário com `events.jsonl` e `trigger(availableNow=True)`), agregando contagem acumulada por `event_type`, ordenado por `event_type` asc; saída CSV `event_type,count`.
- #### [NEW] `src/mercadofacil/rdd.py`
  - **PySpark RDD puro (`SparkContext`)** sem DataFrames: `textFile` -> `map(json.loads)` -> `filter(purchase)` -> `map((int(user_id), float(price)))` -> `reduceByKey` -> `sortByKey(ascending=True)` (ordenação **numérica** de `user_id`!). Somente usuários com ao menos 1 compra; `revenue` com 2 casas; saída CSV `user_id,revenue`.
- #### [NEW] `src/mercadofacil/sql.py`
  - Leitura de diretório contendo `events.parquet` e `products.parquet` via DataFrames, registro de views temporárias e agregação expressa em **SQL** (`SUM(e.price)` onde `e.event_type = 'purchase'`, `JOIN` por `product_id`, `GROUP BY p.category ORDER BY p.category ASC`). Consolidação de `part-*` em arquivo CSV único `category,revenue` com 2 casas.
- #### [NEW] `tests/test_bloco2_spark.py`
  - Testes dos 3 estágios Spark garantindo schema, valores, ordenação numérica e saída em arquivo único (sem sobrar pasta `part-*`).

#### Bloco 3.3 — DW, Viz, Pipeline Integrado e API Local (Peso 8/20)
- #### [NEW] `src/mercadofacil/dw.py`
  - Entrada `revenue_by_category.csv`; Top 5 por `revenue` desc com desempate `category` asc; `rank` de `1..N`; saída `category,revenue,rank` (2 casas).
- #### [NEW] `src/mercadofacil/viz.py`
  - Entrada `top_categories.csv`; `pct_share = revenue / sum(revenue_do_arquivo_entrada) * 100` (2 casas); ordenação `rank` asc; saída `category,revenue,rank,pct_share`.
- #### [NEW] `src/mercadofacil/pipeline.py`
  - Entrada: diretório bruto; executa os estágios internamente em diretório temporário e grava `pipeline_summary.json` com as **7 chaves exatas ordenadas** (`categorias_ranqueadas`, `event_counts`, `ml_accuracy`, `products_por_categoria`, `sentiment_counts` sempre contendo `neg`, `neu` e `pos`, `top_category`, `usuarios_com_receita`).
- #### [NEW] `src/mercadofacil/api.py`
  - `ThreadingHTTPServer` (`0.0.0.0`, porta configurável padrão `8000`, primeiro plano, somente leitura dos 4 arquivos na inicialização).
  - 5 endpoints exatos (`/health`, `/receita-por-categoria`, `/receita-por-categoria/{categoria}`, `/top-categorias` com `rank` int e `revenue`/`pct_share` strings 2 casas, `/resumo`) + erros `404` e `405` com `{"erro": "<mensagem>"}` em JSON UTF-8 chaves ordenadas.
- #### [NEW] `tests/test_bloco3_api.py`
  - Testes de `dw`, `viz`, `pipeline` e suíte obrigatória da `api` (os 5 endpoints, `404`, `405`, tipos exatos e requisições concorrentes via `ThreadPoolExecutor`).
- #### [NEW] `docs/api.md`
  - Contrato completo, comandos para subir/chamar e exemplos reais de requisição/resposta.
- #### [MODIFY] `docs/DECISOES.md`
  - Preencher as 11 entradas da Parte A (6 campos cada, com dados reais medidos na amostra).

---

### Fase 4 — Parte B: Infraestrutura AWS + Job ETL Medalhão (35% da nota)

#### 4A. Base sem AWS — 70% de B (validar 100% antes de abrir o Learner Lab)
- #### [NEW] `aws-lab/infra/versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`, `terraform.tfvars.example`
  - Provider `hashicorp/aws` fixado exatamente em `= 5.31.0`, região `us-east-1`.
  - **Zero recursos IAM** (`aws_iam_*`); `var.lab_role_arn` recebido por variável.
  - Bucket S3 privado provisionado via `aws_cloudformation_stack` (contornando a SCP de `aws_s3_bucket`) com `PublicAccessBlockConfiguration` total.
  - `aws_glue_catalog_database`, `aws_glue_job` (`glueetl`, `glue_version = "4.0"`, worker `G.1X`), upload do script para S3 e `aws_glue_crawler` apontando para `gold/` usando `var.lab_role_arn`.
  - Mínimo 3 `output`s (`bucket_name`, `glue_database_name`, `glue_job_name`, `glue_crawler_name`).
- #### [NEW] `aws-lab/job/etl_mercadofacil.py`
  - Job PySpark compatível com **Spark 3.3 (Glue 4.0) e Spark 3.5.1 (Docker local)**, sem import obrigatório de `awsglue`, aceitando argumentos `--input-base`, `--output-base` (caminhos locais ou `s3://`).
  - **Camada `raw/`:** leitura sem alteração de `events.jsonl` e `products.parquet`/`json`.
  - **Camada `silver/` + `quarentena/`:** validação explícita de (1) tipos, (2) nulos, (3) duplicatas por `event_id`, (4) `event_type` fora de `{view, add_to_cart, purchase}`, (5) `price <= 0` ou inválido. Válidos gravados em Parquet em `silver/`; rejeitados gravados em `quarentena/` com coluna `motivo_rejeicao`.
  - **Camada `gold/`:**
    1. `receita_por_categoria` (mesma regra do estágio `sql`);
    2. `funil_categoria_mes` (contagens de `view`, `add_to_cart`, `purchase`, receita e taxa de conversão por categoria e mês);
    3. Par de comparação física no Athena: `eventos_sem_particao` (Parquet não particionado) vs. `eventos_por_mes` (Parquet particionado por `ano_mes`).
- #### [NEW] `aws-lab/REGRAS_SILVER.md`
  - Documentação formal de cada regra de tipagem, validação, ordem de precedência dos motivos e esquema de `quarentena/`.
- #### [NEW] `aws-lab/scripts/` (`enviar.sh`, `executar_job.sh`, `consultar_athena.sh`, `destruir.sh`)
  - Scripts em `LF` para automação reprodutível, incluindo esvaziamento completo do bucket S3 antes de `terraform destroy`.
- #### [NEW] `tests/test_aws_job_local.py`
  - Execução do `aws-lab/job/etl_mercadofacil.py` em disco dentro do container Docker sobre volume pequeno gerado por `gerar_dados.py` + registros sintéticos inválidos para provar funcionamento de `silver/`, `quarentena/` e `gold/`.

#### 4B. Sessão AWS Learner Lab — 30% de B
- Subir credenciais temporárias da sessão (sem versionar), rodar smoke test com `--volume 50000`, depois gerar e enviar os **5 milhões de eventos** (`aws-lab/data/escala/`, não versionado).
- Executar `terraform apply`, `enviar.sh`, Glue Job até `SUCCEEDED`, Glue Crawler, consultas no Athena (incluindo medição real de bytes escaneados e tempo entre `eventos_sem_particao` e `eventos_por_mes`) e finalizar com `destruir.sh` (`terraform destroy`).
- #### [NEW] `aws-lab/evidencias/` (`01_caller_identity.png` a `06_terraform_destroy.png`)
  - 6 prints obrigatórios com conta/chaves/tokens **mascarados**, **timestamp visível**, `LabRole`/`voclabs` e `us-east-1`.
- #### [NEW] `aws-lab/nuvem.md`
  - 4 seções obrigatórias: (1) Reprodução passo a passo + contorno da SCP; (2) Dimensionamento DPUs + conta completa ponta a ponta para **1 TB por base** (4 TB brutos, preços públicos `us-east-1` com fonte e data, premissas, componente dominante e otimizações); (3) Comparação física medida no Athena; (4) **IAM de menor privilégio** (teórico, sem criar no Lab).
- #### [MODIFY] `docs/DECISOES.md`
  - Preencher as 6 entradas da seção **Nuvem (AWS)**.

---

### Fase 5 — Parte C: Documentação Analítica, Visualização e Uso de IA (25% da nota)

- #### [NEW] `docs/fundamentos.md`
  - Características de Big Data na MercadoFacil com números reais (amostra + escala), estratégia de escalabilidade com trade-offs, riscos éticos e LGPD, e **seção extra "HDFS"** com a conta aberta de blocos de `128 MB` e espaço bruto com replicação `3` para o `events.jsonl` em escala.
- #### [NEW] `docs/modelo-dimensional.md` e `docs/modelo-dimensional.sql`
  - Definição e justificativa do grão, fato e dimensões (esquema estrela), chaves e medidas + arquivo `.sql` separado com DDL completo e consulta analítica de negócio.
- #### [NEW] `docs/visualizacao.md` + `docs/img/grafico_*.png`
  - Ao menos 2 gráficos PNG gerados no host (ex.: receita/participação por categoria e funil ou sentimento vs. rating), cada um com pergunta de negócio, frase de leitura e justificativa técnica do tipo de gráfico.
- #### [NEW] `docs/analise.md`
  - Comparação dos resultados **amostra vs. escala**, explicação técnica de *data leakage* de `event_type_idx`, avaliação crítica da acurácia do `ml` frente a uma **baseline escolhida e justificada** (ex.: classe majoritária `DummyClassifier`), análise `sentiment` vs. `rating`, limitações do léxico e melhorias concretas.
- #### [MODIFY] `docs/planejamento.md`
  - Preencher a seção **5.2 Revisão pós-implementação** registrando tudo que mudou em relação ao planejado e por quê (e ajustar o diagrama se algo mudar).
- #### [NEW] `docs/ia/*.md` e `docs/USO_DE_IA.md`
  - Exportar transcripts via `.agents/skills/registro-uso-ia/scripts/exportar_transcript.py` para `docs/ia/` e consolidar o relatório autoral em `docs/USO_DE_IA.md` coerente com o `git log`.

---

### Fase 6 — Auditoria Final e Pull Request de Entrega

- Conferir 100% de `.agents/skills/checklist-entrega-pr/SKILL.md`:
  - Fork público verificado em aba anônima;
  - `git ls-files --stage run.sh` retornando `100755`;
  - `git diff d4f2b32 HEAD -- data/amostra gerar_dados.py AGENTS.md GEMINI.md CLAUDE.md .cursor .github .kiro` vazio;
  - `git ls-files` sem `.agents/`, `aws-lab/data/`, `*.tfvars`, `*.tfstate*`, `.terraform/`, `.env*`, nem pastas `part-*`.
- Capturar hash de 40 caracteres (`git log -1 --format=%H`), criar branch isolada `entrega-<SEU_RA>` a partir de `professor/master`, adicionar **somente** `entrega/<SEU_RA>.md`, confirmar `git diff --cached --name-status` (1 arquivo) e abrir a PR para `professor:master`.

---

## 5. Verification Plan

### Automated Tests
1. **Quebra de linha e permissão de `run.sh` (Windows -> Linux):**
   ```powershell
   python -c "data=open('run.sh','rb').read(); assert b'\r' not in data, 'CRLF detectado!'"
   git ls-files --stage run.sh
   ```
2. **Build e bateria offline no container Docker (exatamente como a correção):**
   ```powershell
   docker build -t mercadofacil-prova .
   docker run --rm --network none mercadofacil-prova pytest -v
   docker run --rm --network none -w /tmp mercadofacil-prova /app/run.sh wordcount --input /app/data/amostra/titles.txt --output /tmp/wordcount.csv
   ```
   *(Repetido para todos os 10 estágios batch + subida da `api` em background dentro do mesmo container testando `/health` < 30s, os 5 endpoints, `404` e `405` com `{"erro": "..."}` e concorrência).*
3. **Validação de códigos de erro de `run.sh`:**
   - Estágio inexistente, `--input` inexistente e ausência de argumentos devem retornar exit code `!= 0`.
4. **Validação da Parte B Base Local (70% de B):**
   ```powershell
   terraform -chdir=aws-lab/infra fmt -check
   terraform -chdir=aws-lab/infra init -backend=false
   terraform -chdir=aws-lab/infra validate
   docker run --rm --network none mercadofacil-prova pytest tests/test_aws_job_local.py -v
   ```
5. **Auditoria de integridade Git antes da entrega:**
   ```powershell
   git diff d4f2b32 HEAD -- data/amostra gerar_dados.py AGENTS.md GEMINI.md CLAUDE.md .cursor .github .kiro
   git ls-files | Select-String -Pattern "\.agents|aws-lab/data|\.tfstate|\.tfvars$|\.terraform|\.env|part-"
   ```

### Manual Verification
- Inspecionar os 6 prints em `aws-lab/evidencias/` verificando timestamp visível, região `us-east-1`, identidade `LabRole`/`voclabs` e mascaramento total de conta/chaves/tokens.
- Conferir no navegador (aba anônima) se `https://github.com/MaximusPonciano/prova_bigdata_2sem_2026/commit/<HASH>` abre publicamente.
- Conferir na aba **Files changed** da Pull Request no GitHub se aparece exatamente **1 único arquivo** (`entrega/<SEU_RA>.md`).
