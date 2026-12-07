# Planejamento: Plataforma de Dados da MercadoFacil

Documento escrito antes da implementação do `Dockerfile`, do `run.sh`, dos estágios de código e da infraestrutura AWS. Ao final do trabalho, a seção 5.2 será atualizada com o que mudou na prática e o motivo de cada mudança.

## 1. Problema de negócio

A MercadoFacil é um marketplace de e-commerce que produz três conjuntos de dados: eventos de navegação e compra (`view`, `add_to_cart` e `purchase`), catálogo de produtos e avaliações escritas por clientes. Hoje esses dados estão soltos em arquivos heterogêneos e não há um fluxo padronizado para transformá-los em indicadores confiáveis.

O projeto precisa resolver três demandas práticas:

1. Calcular métricas comerciais consistentes (receita por usuário, receita por categoria, ranking das principais categorias e participação percentual `pct_share`), com os mesmos critérios rodando localmente e em escala na AWS.
2. Processar formatos diferentes no mesmo fluxo: texto livre de títulos, catálogo em JSON com garantia de integridade *round-trip*, análise de sentimento em reviews e um modelo simples de conversão de eventos.
3. Expor os resultados para consumo por dois caminhos: uma API HTTP local para consultas rápidas e uma camada analítica no S3 catalogada no Glue para consultas SQL no Athena, separando registros inválidos em quarentena antes das agregações finais.

## 2. Objetivos (mensuráveis)

| Código | Objetivo | Critério de aceite |
|---|---|---|
| O1 | Ambiente offline reprodutível | `Dockerfile` (Python 3.10, JDK 17 e versões exatas de `requirements.txt`) construindo sem erro e rodando todos os estágios via `./run.sh` em `docker run --rm --network none`, a partir de qualquer `pwd`, com saída `0` em sucesso e `!= 0` em erro. |
| O2 | 11 estágios da Parte A | Todos os 11 estágios (`wordcount`, `stream`, `nosql`, `rdd`, `sql`, `ml`, `nlp`, `dw`, `viz`, `pipeline`, `api`) atendendo schema, ordenação, UTF-8 com `\n`, 2 casas decimais para valores/percentuais e 4 casas para acurácia de `ml`. |
| O3 | Testes automatizados | Suíte `pytest` verde dentro do container cobrindo regras de negócio, a propriedade *round-trip* de `nosql` (`parse(print(parse(x))) == parse(x)`) e os 5 endpoints + erros `404`/`405` da `api`. |
| O4 | API local concorrente | `./run.sh api` escutando em `0.0.0.0:8000` em modo somente leitura, respondendo `GET /health` com `{"status": "ok"}` em menos de 30s e suportando requisições simultâneas sem falha. |
| O5 | Pipeline em nuvem (Parte B) | Terraform (`hashicorp/aws` `5.31.0`, `us-east-1`, `LabRole`, sem criar IAM) passando em `fmt -check`, `validate` e `plan`; job PySpark (`aws-lab/job/`) rodando em disco no container e no Glue 4.0 em `raw`, `silver` + `quarentena` e `gold` (2+ tabelas) sobre 5M de eventos; 6 evidências com timestamp, comparação física no Athena e `terraform destroy` limpo por sessão. |
| O6 | Documentação completa (Parte C) | Entrega de `planejamento.md` (+ `arquitetura.png`/`.excalidraw`), `fundamentos.md` (com conta HDFS), `modelo-dimensional.md` + `.sql`, `visualizacao.md` (+ 2+ PNGs), `analise.md`, `api.md`, `DECISOES.md` (6 campos nos 11 estágios, 6 decisões AWS e `Dockerfile`) e `USO_DE_IA.md` + `docs/ia/`. |

## 3. Dados e fontes

Os dados vêm do gerador determinístico `gerar_dados.py` com `seed=42`. O schema é o mesmo na amostra local (`data/amostra/`, imutável no repositório) e no volume em escala (`aws-lab/data/escala/`, gerado localmente quando necessário e ignorado pelo Git).

### 3.1 Inventário real da amostra (`data/amostra/`)

| Arquivo | Formato | Tamanho | Registros | Campos | Observações na amostra |
|---|---|---:|---:|---|---|
| `titles.txt` | Texto | 225 B | 10 linhas | 1 título por linha | 30 tokens via `str.split()`, 14 únicos |
| `products.json` | JSON (array) | 1.488 B | 10 | `product_id`, `category`, `brand`, `price`, `title` | 3 categorias (`eletronicos`: 4, `livros`: 3, `moda`: 3); preços entre `25.57` e `479.03` (média `274.12`) |
| `products.parquet` | Parquet (Snappy) | 4.068 B | 10 | Mesmo schema de `products.json` | Formato colunar tipado |
| `reviews.jsonl` | JSON Lines | 1.787 B | 15 | `review_id`, `product_id`, `rating` (1 a 5), `text` | Ratings `{1: 5, 2: 5, 3: 3, 4: 2}` (nenhuma nota 5); cobre 8 dos 10 produtos |
| `events.jsonl` | JSON Lines | 7.790 B | 60 | `event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts` | `view`: 40, `add_to_cart`: 14, `purchase`: 6 (10% de conversão); 39 usuários (`1000` a `1049`); `ts` de `2024-01-01T00:00:00Z` a `00:59:00Z` (passo 60s); receita total `1816.26` (`livros`: `885.52`, `eletronicos`: `679.58`, `moda`: `251.16`) |
| `events.parquet` | Parquet (Snappy) | 5.798 B | 60 | Mesmo schema de `events.jsonl` | 25,6% menor que `events.jsonl` mesmo com 60 linhas |
| `features.parquet` | Parquet (Snappy) | 6.009 B | 60 | `event_id`, `price`, `price_ratio`, `event_type_idx`, `user_bucket`, `converteu` | 6 positivos (`converteu=1`) e 54 negativos; `event_type_idx` vaza o alvo (`2` = `purchase`) e fica fora do treino |

### 3.2 Volume em escala (`--modo escala --seed 42`)

Pelas fórmulas de `gerar_dados.py`:

- `events`: 5.000.000 linhas (proporção teórica `6:3:1` entre `view`, `add_to_cart` e `purchase`).
- `products`: 250.000 linhas (`volume // 20`), divididas em 5 categorias (`eletronicos`, `livros`, `casa`, `esporte`, `moda`) e 5 marcas (`acme`, `globex`, `initech`, `umbrella`, `soylent`).
- `reviews`: 1.250.000 linhas (`volume // 4`).
- `features.parquet`: 5.000.000 linhas (1 para 1 com `events`).
- `user_id`: domínio fechado de 50 usuários (`1000` a `1049`), gerando alta densidade de eventos por usuário em escala.

## 4. Ferramentas de Big Data (e por que cada uma)

As escolhas seguem as versões fixadas em `requirements.txt` e o requisito técnico de cada estágio:

| Etapa / Camada | Ferramenta | Motivo da escolha |
|---|---|---|
| Container e ambiente | Docker (`python:3.10-slim` + OpenJDK 17 + `requirements.txt`) | Evita diferenças entre o desenvolvimento no Windows e a correção em Linux offline (`--network none`), fixando `pyspark==3.5.1`, `numpy==1.26.4`, `pandas==2.2.2`, `pyarrow==15.0.2`, `scikit-learn==1.4.2`, `pytest==8.2.2` e `hypothesis==6.168.0`. |
| Interface CLI | Bash (`run.sh` em `LF`) | Único ponto de entrada independente de `pwd`, validando estágio, argumentos e código de retorno. |
| `wordcount` | MapReduce explícito em Python | Mantém as etapas *Map*, *Shuffle/Group* e *Reduce* explícitas sobre `titles.txt` sem custo de subida de JVM, preservando `str.split()` case-sensitive e ordenação exata. |
| `stream` | Spark Structured Streaming | Consome `events.jsonl` como fluxo contínuo em vez de leitura em lote, compatível com a chegada sequencial dos eventos (passo de 60s). |
| `nosql` | Coleção de documentos em Python + parser/printer | Catálogos de e-commerce têm atributos descritivos que se encaixam no modelo documental; o parser/printer normaliza tipos e permite provar `parse(print(parse(x))) == parse(x)` nos testes. |
| `rdd` | PySpark RDD (`SparkContext`) | Atende à exigência da API de baixo nível do Spark com transformações (`filter`, `map`, `reduceByKey`, `sortByKey`) e ordenação numérica por `user_id`. |
| `sql` | PySpark SQL / DataFrames | Lê `events.parquet` e `products.parquet` em formato colunar, faz o join por `product_id` em SQL e consolida a pasta `part-*` em um único CSV. |
| `ml` | `scikit-learn` (`DecisionTreeClassifier`) + `pyarrow`/`pandas` | Atende exatamente aos parâmetros fixos do contrato (`random_state=42`, split 70/30, 3 features numéricas sem `event_type_idx`). |
| `nlp` | Classificador léxico em Python | Aplica de forma determinística e offline as 14 palavras positivas e 9 negativas sobre `reviews.jsonl`. |
| `dw`, `viz` e gráficos | Python no container (`dw`/`viz`) + `matplotlib` no host (PNG) | `dw` e `viz` rodam dentro do container offline encadeados à saída de `sql`. Os gráficos PNG (`docs/img/*.png`) são gerados fora da imagem, no host, para não adicionar bibliotecas fora de `requirements.txt` ao container. |
| `api` | `http.server` + `ThreadingHTTPServer` (stdlib Python) | Zero dependências extras, sobe em menos de 1s em `0.0.0.0:8000`, atende requisições concorrentes em modo somente leitura e dá controle direto sobre os retornos `404` e `405` com `{"erro": "..."}`. |
| IaC (Parte B) | Terraform (`hashicorp/aws` `5.31.0`) | Cria e destrói toda a infra a cada sessão de 4h no Learner Lab (`us-east-1`), usando `LabRole` por ARN sem declarar IAM e criando o bucket S3 privado via `aws_cloudformation_stack` para contornar a SCP que bloqueia `aws_s3_bucket`. |
| ETL e consulta (Parte B) | S3 + AWS Glue 4.0 (Spark 3.3) + Glue Crawler/Catalog + Athena | Organiza o lago em `raw`, `silver` + `quarentena` e `gold` em Parquet. O mesmo job PySpark roda localmente em disco no container (Spark 3.5.1, sem `awsglue`) e no Glue 4.0, com o Athena medindo volume escaneado nas tabelas catalogadas. |

## 5. Arquitetura

![Arquitetura da Plataforma de Dados da MercadoFacil](img/arquitetura.png)

Arquivo editável: [docs/img/arquitetura.excalidraw](img/arquitetura.excalidraw) (Excalidraw).

### 5.1 Decisões de desenho

1. **Três fronteiras de execução (Container, Host e AWS):** a origem (`gerar_dados.py`, `seed=42`) e a regra de receita por categoria são compartilhadas, mas o que roda no container Docker offline (`--network none`) fica completamente isolado da AWS. A geração de gráficos em `matplotlib` fica no host (fora da imagem) para manter o container enxuto e fiel ao `requirements.txt`.
2. **Estágios independentes separados da cadeia `sql -> dw -> viz`:** na correção automática cada estágio roda isolado via `./run.sh`. No desenho, os 6 estágios independentes (`stream`, `wordcount`, `nosql`, `rdd`, `nlp`, `ml`) ficam separados da cadeia encadeada (`sql -> dw -> viz`) e do `pipeline`, que executa o fluxo inteiro até gerar `pipeline_summary.json`. Os 4 arquivos finais se reúnem no diretório de resultados.
3. **API local somente leitura:** `./run.sh api` carrega na inicialização apenas `revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e `pipeline_summary.json` em memória e serve as consultas concorrentes em JSON UTF-8 ordenado, sem gravar nada em disco.
4. **Medalhão (`raw -> silver + quarentena -> gold`) com execução dupla:** na AWS, `aws s3 sync` envia o dataset de 5M sem alterações para `raw/` (deixando mapeado um ponto de extensão condicional para Kafka/Kinesis em um cenário de ingestão contínua). O job em `aws-lab/job/` valida tipos, nulos, duplicatas por `event_id`, domínio de `event_type` e preços (`> 0`), gravando registros válidos em `silver/`, rejeitados com motivo em `quarentena/` e tabelas de negócio em `gold/` (`receita_por_categoria`, `funil_categoria_mes` e o par de tabelas para o teste de organização física no Athena). Por não importar `awsglue`, o mesmo script roda em disco dentro do container Docker sobre volume reduzido e dados inválidos de teste antes de gastar tempo de sessão no Learner Lab.
5. **Infraestrutura descartável por sessão:** tudo em `aws-lab/infra/` usa `hashicorp/aws` `5.31.0`, recebe `LabRole` por variável, cria o bucket privado via CloudFormation e é removido ao final de cada sessão com esvaziamento prévio e `terraform destroy` via `aws-lab/scripts/`.

### 5.2 Revisão pós-implementação (o que mudou e por quê)

Ao concluir a implementação das Partes A e B, a arquitetura manteve as três fronteiras planejadas (Container Docker offline, Host e AWS Learner Lab), com quatro ajustes práticos descobertos durante os testes reais:

1. **Isolamento de rede do PySpark no container (`SPARK_LOCAL_IP=127.0.0.1`):** sob `docker run --rm --network none`, o Docker não resolve o hostname do container em `/etc/hosts`, causando `UnknownHostException` na subida da JVM do Spark. Fixamos `SPARK_LOCAL_IP=127.0.0.1` no `Dockerfile`, no `run.sh` e em `spark_utils.py`.
2. **Compatibilidade de `PRINTF` no Spark SQL (`sql.py`):** no Spark 3.5.1, `PRINTF('%.2f', DECIMAL)` lançou `IllegalFormatConversionException`; passamos a somar com precisão exata em `DECIMAL(18, 2)` e converter apenas o resultado final para `DOUBLE` antes da formatação.
3. **Propagação DNS do bucket CloudFormation (`s3_use_path_style = true`):** na primeira tentativa de `terraform apply`, o `aws_s3_object` falhou tentando resolver o subdomínio virtual-hosted do bucket recém-criado. Ativar `s3_use_path_style = true` em `aws-lab/infra/versions.tf` e referenciar `var.bucket_name` em `locals` (evitando índice `known after apply` no `plan`) resolveu o provisionamento e o `destroy` limpo (`5 destroyed`).
4. **Encerramento do job no AWS Glue 4.0:** o smoke test com `50.000` eventos revelou que o runner do Glue 4.0 trata `raise SystemExit(0)` no final do script como falha (`SystemExit: 0`). Removemos o `SystemExit(0)` em `aws-lab/job/etl_mercadofacil.py` e adicionamos `repartition("ano_mes")` + `--shuffle-partitions 16`, permitindo que a execução completa sobre os `5.000.000` de eventos concluísse em `SUCCEEDED` (`190s`, `380,0 DPU-s`) e reduzisse em `92,01%` os bytes escaneados no Athena.

## 6. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|---|---|---|---|
| Quebra de linha `CRLF` em `run.sh` ou nos CSVs gerados no Windows | Alto (zera execução no Linux) | Alta | Salvar `run.sh` em `LF` (`\n`) com permissão `100755` no Git e gravar CSVs/JSONs com `encoding="utf-8"` e `newline="\n"`. |
| Saída fragmentada (`part-*`) do Spark | Alto (quebra `--output` como arquivo único) | Média | Consolidar a saída no caminho exato de `--output` e apagar o diretório temporário antes de encerrar. |
| Vazamento de alvo (*data leakage*) no estágio `ml` | Médio (acurácia artificial 1.0) | Baixa | Fixar a lista `["price", "price_ratio", "user_bucket"]` sem `event_type_idx` e cobrir com teste em `pytest`. |
| SCP do Learner Lab bloqueando `aws_s3_bucket` e criação de IAM | Alto (quebra `terraform apply`) | Alta | Não declarar recursos `aws_iam_*`, usar `LabRole` por variável e provisionar o bucket privado via `aws_cloudformation_stack`. |
| Sessão de ~4h do Learner Lab expirar no meio da execução | Alto (perda de progresso ou recursos órfãos) | Média | Validar Terraform (`fmt`, `validate`, `plan`) e o job PySpark localmente no Docker antes de abrir a sessão; testar na AWS com `--volume` pequeno antes dos 5M e rodar `terraform destroy` ao encerrar. |
| Diferença entre PySpark 3.5.1 (Docker) e Glue 4.0 (Spark 3.3) | Médio (roda local e falha na AWS) | Média | Evitar APIs exclusivas do Spark 3.4/3.5, isolar qualquer dependência de `awsglue` e validar em volume reduzido no Glue antes dos 5M. |
| Dependência de rede em tempo de execução no container | Alto (falha com `--network none`) | Média | Instalar tudo no `docker build` e testar todos os estágios e a API com `--network none`. |
| Credenciais AWS ou `aws-lab/data/` irem para o Git | Crítico (viola regra da prova) | Baixa | Manter `.gitignore` e `aws-lab/.gitignore` intactos, mascarar conta e chaves nos prints e revisar `git status` antes de cada commit. |

## 7. Cronograma

O trabalho está dividido em 6 fases, com commits pequenos ao final de cada entrega:

| Fase | Estimativa | Escopo | Entregáveis | Verificação |
|---|---|---|---|---|
| Fase 0 (concluída) | 30 min | Fork público e inspeção dos dados | `origin` no fork, estrutura de pastas, números reais da amostra levantados | `git remote -v` e `git diff` vazio nos originais |
| Fase 1 (atual) | 1 h | Planejamento e diagrama antes do código | `docs/planejamento.md`, `docs/img/arquitetura.excalidraw` e `arquitetura.png` | 7 seções completas, desenho com local/nuvem/API e commit antes do código |
| Fase 2 | 1 h | Container e interface CLI | `Dockerfile`, `run.sh` (`LF`, `100755`), entrada do ambiente em `docs/DECISOES.md` | `docker build` e teste offline com `--network none` e `-w /tmp` |
| Fase 3 | 4 a 6 h | Parte A: 11 estágios e testes em 3 blocos (`wordcount/nosql/nlp/ml`, `stream/rdd/sql`, `dw/viz/pipeline/api`) | `src/`, `tests/`, `docs/api.md`, 11 entradas em `docs/DECISOES.md` | `pytest` verde e todos os estágios rodando offline no Docker |
| Fase 4 | 1 sessão (3 a 4 h) | Parte B: base local (70%) + execução na AWS (30%) | `aws-lab/infra/`, `aws-lab/job/`, `REGRAS_SILVER.md`, `nuvem.md`, 6 prints em `evidencias/`, 6 entradas em `DECISOES.md` | `fmt`/`validate`/`plan`, job local, Glue `SUCCEEDED`, Athena comparado e `terraform destroy` |
| Fase 5 | 2 a 3 h | Fechamento da Parte C e PR de entrega | `fundamentos.md`, `modelo-dimensional.md/.sql`, `visualizacao.md` (+ 2+ PNGs), `analise.md`, revisão de `planejamento.md`, `DECISOES.md`, `USO_DE_IA.md` + `docs/ia/`, PR com `entrega/<SEU_RA>.md` | Conferência final dos requisitos e PR contendo apenas `entrega/<SEU_RA>.md` |
