# Planejamento do Projeto — Plataforma de Dados da MercadoFacil

> **Status do documento:** Planejamento inicial elaborado e commitado **antes** da implementação do `Dockerfile`, do `run.sh`, dos estágios de código e da infraestrutura em nuvem. Ao final do projeto (Fase 5), a seção de revisão pós-implementação será atualizada registrando o que mudou em relação ao planejado e por quê.

---

## 1. Problema de Negócio

A **MercadoFacil** é um marketplace de e-commerce que gera continuamente três grandes domínios de dados: eventos de navegação e compra no funil (`view` → `add_to_cart` → `purchase`), catálogo de produtos e avaliações textuais de clientes (`reviews`). Atualmente, a empresa não dispõe de um pipeline padronizado e reprodutível capaz de:

1. **Consolidar métricas comerciais confiáveis** — como receita por usuário, receita por categoria, ranking das principais categorias e participação percentual (`pct_share`) — tanto em ambiente local reprodutível quanto em escala na nuvem.
2. **Extrair sinais de produto e cliente a partir de dados heterogêneos** — combinando texto livre de títulos (indexação/contagem de termos), catálogo semiestruturado (modelo NoSQL com garantia de integridade *round-trip*), análise de sentimento em avaliações textuais e predição de conversão de eventos.
3. **Disponibilizar os indicadores processados para consumo analítico e operacional** — via API HTTP local para aplicações internas/dashboards e via camada analítica em nuvem (S3 + Glue Data Catalog + Amazon Athena) para consultas SQL em larga escala, garantindo governança de qualidade de dados (quarentena de registros inválidos) e controle de custos.

---

## 2. Objetivos (Mensuráveis)

| # | Objetivo | Meta Mensurável / Critério de Aceite |
|---|---|---|
| O1 | **Reprodutibilidade offline do ambiente** | Construir `Dockerfile` (Python 3.10 + JDK 17 + versões exatas de `requirements.txt`) com execução bem-sucedida de todos os estágios via `./run.sh` em `docker run --rm --network none`, funcionando a partir de qualquer diretório (`pwd`) e retornando código `0` em sucesso e `!= 0` em erro. |
| O2 | **Entrega integral dos 11 estágios da Parte A** | 11/11 estágios (`wordcount`, `stream`, `nosql`, `rdd`, `sql`, `ml`, `nlp`, `dw`, `viz`, `pipeline`, `api`) atendendo 100% dos contratos de schema, ordenação, encoding UTF-8 (`\n`), casas decimais (`2` para valores/percentuais; `4` para acurácia) e requisito de competência técnica. |
| O3 | **Qualidade verificada por testes automatizados** | Suíte `pytest` executando no container cobrindo regras de negócio dos estágios, prova da propriedade *round-trip* de `nosql` (`parse(print(parse(x))) == parse(x)`) e testes dos 5 endpoints + erros `404`/`405` da `api`. |
| O4 | **Serviço HTTP local disponível e concorrente** | Estágio `api` escutando em `0.0.0.0:8000` (somente leitura), respondendo `GET /health` com `{"status": "ok"}` em **menos de 30 segundos** e atendendo requisições concorrentes sem erro. |
| O5 | **Pipeline escalável em nuvem (Parte B — AWS Learner Lab)** | Infraestrutura Terraform (`aws` `5.31.0`, `us-east-1`, `LabRole`, zero recursos IAM criados) passando em `terraform fmt -check`, `validate` e `plan`; job PySpark (`aws-lab/job/`) rodando tanto localmente em disco quanto no Glue 4.0 em 3 camadas (`raw` → `silver` + `quarentena` → `gold` com 2+ tabelas) sobre os 5M de eventos; 6 evidências com timestamp e comparação física no Athena; `terraform destroy` limpo ao fim de cada sessão. |
| O6 | **Documentação técnica rastreável (Parte C)** | Entrega completa de `planejamento.md` (+ `arquitetura.png`/`.excalidraw`), `fundamentos.md` (incluindo conta HDFS), `modelo-dimensional.md` + `.sql`, `visualizacao.md` (+ 2+ PNGs), `analise.md`, `api.md`, `DECISOES.md` (6 campos em todos os 11 estágios + 6 decisões AWS + `Dockerfile`) e `USO_DE_IA.md` + `docs/ia/`. |

---

## 3. Dados e Fontes

Todos os dados do projeto são gerados de forma determinística por `gerar_dados.py` (`seed=42`), preservando o mesmo schema entre a **amostra local** (`data/amostra/`, imutável no repositório) e o **dataset em escala** (`aws-lab/data/escala/`, gerado sob demanda e não versionado).

### 3.1 Inventário real da amostra (`data/amostra/`)

| Arquivo | Formato | Tamanho | Registros | Schema / Campos | Métricas reais observadas na amostra |
|---|---|---:|---:|---|---|
| `titles.txt` | Texto puro | 225 B | 10 linhas | 1 título de produto por linha | 30 tokens (`str.split()`), 14 tokens únicos |
| `products.json` | JSON (array) | 1.488 B | 10 | `product_id` (int), `category` (str), `brand` (str), `price` (float), `title` (str) | 3 categorias presentes (`eletronicos`: 4, `livros`: 3, `moda`: 3); preços de `25.57` a `479.03` (média `274.12`) |
| `products.parquet` | Parquet (Snappy) | 4.068 B | 10 | Mesmo schema de `products.json` | Armazenamento colunar tipado |
| `reviews.jsonl` | JSON Lines | 1.787 B | 15 | `review_id` (str), `product_id` (int), `rating` (int 1–5), `text` (str) | Distribuição de ratings: `{1: 5, 2: 5, 3: 3, 4: 2}` (sem nota 5 na amostra); cobre 8 de 10 produtos |
| `events.jsonl` | JSON Lines | 7.790 B | 60 | `event_id` (str), `user_id` (int), `product_id` (int), `event_type` (str), `price` (float), `ts` (int epoch) | `view`: 40, `add_to_cart`: 14, `purchase`: 6 (taxa de conversão de 10%); 39 usuários únicos (`1000–1049`); janela `2024-01-01T00:00:00Z` a `00:59:00Z` (passo 60s); receita total (`purchase`): **1.816,26** (`livros`: `885.52`, `eletronicos`: `679.58`, `moda`: `251.16`) |
| `events.parquet` | Parquet (Snappy) | 5.798 B | 60 | Mesmo schema de `events.jsonl` | ~25,6% menor que `events.jsonl` mesmo em volume mínimo |
| `features.parquet` | Parquet (Snappy) | 6.009 B | 60 | `event_id`, `price`, `price_ratio`, `event_type_idx`, `user_bucket`, `converteu` | 6 positivos (`converteu=1`) e 54 negativos; `event_type_idx` vaza o alvo (`2` = `purchase`) e é excluída do treino |

### 3.2 Projeção do dataset em escala (`--modo escala --seed 42`)

Com base nas fórmulas determinísticas de `gerar_dados.py`:
- **Eventos (`events`):** `5.000.000` registros (proporção teórica de funil `6:3:1` entre `view`, `add_to_cart` e `purchase`).
- **Produtos (`products`):** `250.000` registros (`volume // 20`), distribuídos nas 5 categorias fixas (`eletronicos`, `livros`, `casa`, `esporte`, `moda`) e 5 marcas (`acme`, `globex`, `initech`, `umbrella`, `soylent`).
- **Avaliações (`reviews`):** `1.250.000` registros (`volume // 4`).
- **Features (`features.parquet`):** `5.000.000` registros derivados 1:1 de `events`.
- **Usuários (`user_id`):** domínio fechado de 50 usuários (`1000–1049`), concentrando alta densidade de eventos por usuário em escala.

---

## 4. Ferramentas de Big Data (e por que cada uma)

As escolhas abaixo respeitam as versões fixadas em `requirements.txt` e os requisitos de competência de cada módulo da plataforma:

| Camada / Estágio | Ferramenta / Tecnologia | Por que foi escolhida para a MercadoFacil |
|---|---|---|
| **Empacotamento e Reprodutibilidade** | **Docker** (`python:3.10-slim` + OpenJDK 17 + `requirements.txt`) | Garante paridade exata entre o desenvolvimento no Windows e a execução offline (`--network none`) em Linux exigida na correção, encapsulando JVM 17 para o PySpark e dependências pinadas (`pyspark==3.5.1`, `pandas==2.2.2`, `pyarrow==15.0.2`, `scikit-learn==1.4.2`, `pytest==8.2.2`, `hypothesis==6.168.0`). |
| **Interface de Execução** | **Bash (`run.sh`, LF)** | Contrato único de entrada independente do diretório atual (`pwd`), centralizando roteamento dos 11 estágios, validação de argumentos e códigos de saída padronizados. |
| **Processamento Batch Distribuído (`wordcount`)** | **Paradigma MapReduce explícito em Python** | Torna explícitas as fases *Map*, *Shuffle/Group* e *Reduce* sobre `titles.txt` sem sobrecarga de inicialização de JVM, mantendo controle estrito de tokenização `str.split()` case-sensitive e ordenação determinística. |
| **Processamento em Fluxo (`stream`)** | **Spark Structured Streaming / Consumo em Fluxo** | Atende ao requisito de ingestão contínua linha a linha/micro-lote sobre `events.jsonl` (sem leitura batch direta), refletindo a natureza sequencial temporal (`ts` a cada 60s) do funil de eventos da MercadoFacil. |
| **Catálogo Semiestruturado (`nosql`)** | **Modelo Documental (JSON/Coleção de Documentos) + Parser/Printer** | Produtos de marketplace têm atributos descritivos e extensíveis naturalmente representados como documentos indexáveis por `product_id` e agregáveis por `category`. O *parser/printer* garante normalização de tipos e propriedade *round-trip* validada em testes. |
| **Processamento Distribuído de Baixo Nível (`rdd`)** | **PySpark RDD (`SparkContext`)** | Cumpre o requisito da API de mais baixo nível do Spark com transformações (`filter`, `map`, `reduceByKey`, `sortByKey`) e ações explícitas para calcular receita por `user_id` com ordenação numérica. |
| **Consultas Analíticas Estruturadas (`sql`)** | **PySpark SQL / DataFrames** | Aproveita leitura colunar nativa de `events.parquet` e `products.parquet` (Snappy), otimizador Catalyst para junção por `product_id` e agregação expressa diretamente em SQL; saída `part-*` consolidada em arquivo CSV único. |
| **Machine Learning (`ml`)** | **scikit-learn (`DecisionTreeClassifier`) + `pyarrow`/`pandas`** | Contrato exige árvore de decisão determinística (`random_state=42`) com split `70/30` sobre 3 features numéricas (`price`, `price_ratio`, `user_bucket`), removendo `event_type_idx` para evitar vazamento de alvo (*data leakage*). |
| **Processamento de Linguagem Natural (`nlp`)** | **Classificador Léxico Determinístico em Python** | Permite avaliação transparente e reprodutível do vocabulário controlado de `reviews.jsonl` (14 termos positivos, 9 negativos) sem dependência de modelos externos ou rede. |
| **Data Warehouse & Visualização (`dw`, `viz`)** | **Transformações Analíticas + Modelo Dimensional SQL + Matplotlib/Pillow (PNG)** | Encadeia o resultado do `sql` para ranking Top 5 (`dw`) e cálculo de participação (`viz`), alimentando a API local, o modelo estrela (`docs/modelo-dimensional.sql`) e os gráficos de negócio. |
| **Serviço de Consulta Local (`api`)** | **Servidor HTTP concorrente em Python (`ThreadingHTTPServer` ou ASGI/WSGI leve sem dependências externas)** | Roda em processo próprio em `0.0.0.0:8000` sem depender de rede externa, inicializa em menos de 1 segundo (bem abaixo do teto de 30s para `/health`), atende requisições concorrentes em modo somente leitura e controla exatamente os envelopes JSON de erro `404`/`405`. |
| **Infraestrutura como Código (Parte B)** | **Terraform (`hashicorp/aws` `5.31.0`)** | Provisionamento reprodutível e destrutível (`terraform destroy` ao fim de cada sessão de 4h) no AWS Academy Learner Lab (`us-east-1`), usando `LabRole` por ARN (sem criar IAM) e contorno compatível com a SCP que bloqueia `aws_s3_bucket`. |
| **ETL em Escala e Consulta Serverless (Parte B)** | **Amazon S3 + AWS Glue 4.0 (PySpark) + Glue Crawler/Catalog + Amazon Athena** | Arquitetura Medalhão (`raw` → `silver` + `quarentena` → `gold`) em Parquet sobre S3 com processamento distribuído serverless no Glue 4.0 (mesmo script executável localmente em disco) e consultas SQL sob demanda no Athena com medição de bytes escaneados. |

---

## 5. Arquitetura

![Arquitetura da Plataforma de Dados da MercadoFacil](img/arquitetura.png)

> **Arquivo-fonte editável:** [docs/img/arquitetura.excalidraw](img/arquitetura.excalidraw) (compatível com [Excalidraw](https://excalidraw.com)).

### 5.1 Decisões de Desenho da Arquitetura

1. **Separação explícita entre Ambiente Local (Parte A) e Nuvem AWS (Parte B):**
   A plataforma compartilha o mesmo gerador de dados determinístico (`gerar_dados.py`, `seed=42`) e o mesmo contrato de regras de negócio (como o cálculo de receita por categoria), mas isola claramente o que roda **100% offline dentro do container Docker** (os 11 estágios de `./run.sh`, testes e API local na porta `8000`) do que roda na **AWS `us-east-1` no Learner Lab** (S3, Glue 4.0, Glue Crawler/Catalog e Athena). Essa separação garante que a Parte A nunca dependa de rede ou credenciais AWS.
2. **Orquestração desacoplada por arquivos intermediários:**
   Cada estágio da Parte A pode ser executado isoladamente pela suíte de correção via `./run.sh <estagio> --input ... --output ...`, enquanto o estágio `pipeline` orquestra o encadeamento completo a partir do diretório bruto até gerar `pipeline_summary.json`. Nos estágios encadeados (`sql` → `dw` → `viz`), o contrato de saída de um estágio é exatamente a entrada do seguinte.
3. **API local como camada de consumo somente leitura:**
   A API (`./run.sh api --input <dir> --port 8000`) lê na inicialização os 4 artefatos consolidados (`revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`) e mantém o estado em memória para responder consultas concorrentes em JSON UTF-8 ordenado, sem nunca modificar arquivos em disco.
4. **Arquitetura Medalhão (`raw` → `silver` + `quarentena` → `gold`) com execução dupla:**
   Na Parte B, os dados brutos em escala entram intactos em `raw/` para permitir reprocessamento; a camada `silver/` aplica tipagem e validações de integridade (nulos, duplicatas por `event_id`, domínio de `event_type`, preços inválidos), desviando registros rejeitados para `quarentena/` com motivo explícito; e a camada `gold/` entrega tabelas analíticas prontas para o Glue Crawler e consultas SQL no Athena. O mesmo script PySpark aceita caminhos locais ou `s3://`, permitindo validar toda a lógica de `silver` e `gold` localmente no container Docker antes de consumir horas do Learner Lab.
5. **Governança de IaC e ciclo de vida efêmero no Learner Lab:**
   Toda a infraestrutura AWS é declarada em `aws-lab/infra/` com `hashicorp/aws` fixado em `5.31.0`, recebendo `LabRole` por variável e garantindo esvaziamento e remoção do bucket no `terraform destroy` ao término de cada sessão.

### 5.2 Revisão Pós-Implementação (O que mudou e por quê)

*Seção reservada para atualização na Fase 5 (fechamento da Parte C), registrando eventuais ajustes realizados durante a implementação dos estágios, da API local e da execução no AWS Academy Learner Lab.*

---

## 6. Riscos e Mitigações

| Risco | Impacto | Probabilidade | Estratégia de Mitigação |
|---|---|---|---|
| **Quebra de linha `CRLF` no Windows em `run.sh` ou CSVs** | Alto (zera execução no container Linux) | Alta | Forçar `LF` (`\n`) em `run.sh`, garantir bit executável `100755` no Git e gravar todos os CSVs/JSONs com `encoding="utf-8"` e `newline="\n"`. |
| **Saída fragmentada (`part-*`) do Spark** | Alto (quebra contrato de `--output` como arquivo único) | Média | Consolidar a saída do Spark em arquivo único no caminho exato de `--output` e remover diretórios temporários antes de encerrar o processo. |
| **Vazamento de alvo (*data leakage*) no estágio `ml`** | Médio (acurácia artificial 1.0 e erro de contrato) | Baixa | Fixar explicitamente a lista de features `["price", "price_ratio", "user_bucket"]` sem `event_type_idx` e validar o resultado com teste automatizado. |
| **SCP do Learner Lab bloqueando `aws_s3_bucket` e criação de IAM** | Alto (falha no `terraform apply` e reprovação na Parte B) | Alta | Não declarar nenhum recurso `aws_iam_*`; receber `LabRole` por variável; usar alternativa compatível com o Learner Lab para criar/esvaziar/destruir o bucket privado e documentar em `aws-lab/nuvem.md`. |
| **Expiração da sessão de ~4h do AWS Learner Lab** | Alto (perda de tempo ou recursos órfãos) | Média | Validar 100% do Terraform (`fmt`, `validate`, `plan`) e do job PySpark **localmente no Docker** antes de abrir a sessão AWS; testar na AWS primeiro com `--volume` reduzido e só depois com 5M; rodar `terraform destroy` ao fim de cada sessão. |
| **Execução offline (`--network none`) falhar por download em runtime** | Alto (estágios não executam na correção) | Média | Instalar todas as dependências durante o `docker build` e testar todos os estágios e a API com `docker run --rm --network none`. |
| **Vazamento de credenciais AWS ou arquivos proibidos no Git** | Crítico (violação de segurança e regras da prova) | Baixa | Manter `.agents/` em `.git/info/exclude`, respeitar `aws-lab/.gitignore` (`*.tfvars`, `*.tfstate*`, `aws-lab/data/`), mascarar conta/chaves nos prints e checar `git status`/`git diff` antes de cada commit. |

---

## 7. Cronograma

O desenvolvimento segue 6 fases sequenciais, com commits pequenos e verificações automatizadas ao final de cada marco:

| Fase | Escopo Principal | Entregáveis-Chave | Critério de Pronto (Verificação) |
|---|---|---|---|
| **Fase 0** *(Concluída)* | Setup do fork público, isolamento de `.agents/` e reconhecimento dos dados | `origin` apontando para o fork, estrutura de pastas criada, métricas reais de `data/amostra/` levantadas | `git remote -v`, `git diff` vazio nos arquivos intocáveis |
| **Fase 1** *(Atual)* | Planejamento e desenho de arquitetura antes do código | `docs/planejamento.md`, `docs/img/arquitetura.png`, `docs/img/arquitetura.excalidraw` | Checklist `revisao-documentacao` (seção 1) + commit anterior a qualquer código |
| **Fase 2** | Ambiente reprodutível | `Dockerfile`, `run.sh` (`LF`, `100755`), entrada de ambiente em `docs/DECISOES.md` | `docker build` + teste offline (`--network none` e `-w /tmp`) via `validacao-docker` |
| **Fase 3** | Parte A — 11 estágios + testes em 3 blocos (`wordcount/nosql/nlp/ml` → `stream/rdd/sql` → `dw/viz/pipeline/api`) | `src/`, `tests/`, `docs/api.md`, entradas dos 11 estágios em `docs/DECISOES.md` | `pytest` verde + `revisao-estagio` + execução completa offline no Docker |
| **Fase 4** | Parte B — Base local (70%) + execução na AWS Learner Lab (30%) | `aws-lab/infra/*.tf`, `aws-lab/job/`, `aws-lab/REGRAS_SILVER.md`, `aws-lab/nuvem.md`, 6 prints em `aws-lab/evidencias/`, 6 entradas AWS em `docs/DECISOES.md` | `terraform fmt/validate/plan`, job local OK, Glue `SUCCEEDED`, Athena comparado, `terraform destroy` OK |
| **Fase 5** | Fechamento da Parte C + Entrega via PR | `fundamentos.md`, `modelo-dimensional.md/.sql`, `visualizacao.md` (+ 2+ PNGs), `analise.md`, revisão final de `planejamento.md`, `DECISOES.md`, `USO_DE_IA.md` + `docs/ia/`, PR com `entrega/<SEU_RA>.md` | Checklists `revisao-documentacao`, `registro-uso-ia` e `checklist-entrega-pr` |
