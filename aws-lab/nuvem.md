# Operação em Nuvem — AWS Academy Learner Lab (Parte B)

Este documento registra a reprodução completa da infraestrutura em nuvem da MercadoFacil na região `us-east-1` (AWS Academy Learner Lab), o dimensionamento e a estimativa de custo de ponta a ponta para 1 TB por base, a comparação experimental de organização física no Amazon Athena e a política teórica de IAM de menor privilégio para produção.

---

## 1. Reprodução passo a passo (do zero ao `terraform destroy`)

### Restrições contornadas no AWS Academy Learner Lab

1. **Bloqueio de `aws_s3_bucket` por SCP:** o recurso nativo `aws_s3_bucket` do provider AWS é bloqueado pela SCP do Learner Lab. Contornei provisionando o bucket S3 privado por meio de `aws_cloudformation_stack` (`AWS::S3::Bucket` com `PublicAccessBlockConfiguration` total, criptografia `AES256` e `DeletionPolicy: Delete`), mantendo o gerenciamento 100% dentro do Terraform.
2. **Esvaziamento obrigatório antes do `destroy`:** para evitar falha `BucketNotEmpty` na exclusão da stack CloudFormation, adicionei um recurso `terraform_data.esvaziar_bucket_no_destroy` dependente da stack (que executa `aws s3 rm s3://<bucket> --recursive` na fase de destruição) e reforcei a limpeza no script `aws-lab/scripts/destruir.sh`.
3. **Propagação DNS de bucket S3 recém-criado:** logo após o CloudFormation criar o bucket, o `aws_s3_object` falhou na primeira tentativa com erro de resolução DNS do subdomínio virtual-hosted. Adicionar `s3_use_path_style = true` em `aws-lab/infra/versions.tf` resolveu definitivamente o upload imediato.
4. **Proibição de criar IAM:** nenhum recurso `aws_iam_*` foi declarado; todos os recursos Glue recebem o ARN da `LabRole` via variável `var.lab_role_arn`.
5. **Comportamento de `SystemExit(0)` no AWS Glue 4.0:** durante o smoke test inicial com 50.000 eventos, o job concluiu toda a gravação de `silver/`, `quarentena/` e `gold/` em 88s, mas o runner do Glue 4.0 marcou `FAILED: SystemExit: 0` porque `raise SystemExit(0)` é tratado como exceção não capturada no ambiente Glue. Chamar `main(sys.argv[1:])` diretamente no bloco `__main__` resolveu o encerramento com `SUCCEEDED`.

### Sequência exata de comandos

```bash
# 1. Configurar credenciais temporarias obtidas em AWS Details -> Show (nunca versionar)
export AWS_DEFAULT_REGION=us-east-1
aws sts get-caller-identity

# 2. Preparar variaveis locais (terraform.tfvars e ignorado pelo .gitignore)
cp aws-lab/infra/terraform.tfvars.example aws-lab/infra/terraform.tfvars
# Editar lab_role_arn (arn:aws:iam::<CONTA>:role/LabRole) e bucket_name unico

# 3. Validar e provisionar infraestrutura (Terraform + provider hashicorp/aws 5.31.0)
terraform -chdir=aws-lab/infra fmt -check
terraform -chdir=aws-lab/infra init
terraform -chdir=aws-lab/infra validate
terraform -chdir=aws-lab/infra plan
terraform -chdir=aws-lab/infra apply -auto-approve

# 4. Smoke test inicial com volume reduzido (50.000 eventos)
./aws-lab/scripts/gerar_escala.sh 50000
./aws-lab/scripts/enviar.sh
./aws-lab/scripts/executar_job.sh

# 5. Geracao do dataset completo em escala (5.000.000 eventos, seed=42) e upload para raw/
./aws-lab/scripts/gerar_escala.sh 5000000
./aws-lab/scripts/enviar.sh

# 6. Execucao do AWS Glue Job 4.0 ate SUCCEEDED e catalogacao pelo Glue Crawler
./aws-lab/scripts/executar_job.sh

# 7. Consultas analiticas e comparacao de organizacao fisica no Amazon Athena
./aws-lab/scripts/consultar_athena.sh 2024-06

# 8. Encerramento obrigatorio ao fim de cada sessao (esvazia bucket + terraform destroy)
./aws-lab/scripts/destruir.sh
```

### Evidências coletadas (`aws-lab/evidencias/`)

Todas as 6 capturas em `aws-lab/evidencias/` registram a saída real dos comandos CLI executados durante a sessão do Learner Lab, exibindo timestamp UTC/local visível, região `us-east-1`, identidade `voclabs`/`LabRole` e conta AWS mascarada (`5568****8808`):

1. `01_caller_identity.png` — `aws sts get-caller-identity` (`voclabs`, `us-east-1`);
2. `02_terraform_apply.png` — `terraform apply` concluído com os 6 outputs;
3. `03_s3_escala.png` — `aws s3 ls s3://mercadofacil-datalake-maximus-2026/raw/ --recursive --human-readable --summarize` (`7 objetos`, `938.7 MiB`);
4. `04_glue_job_succeeded.png` — Glue Job `mercadofacil-etl-medalhao` em `SUCCEEDED` (`190s`, `380.0 DPUSeconds`, `2x G.1X`, `silver/` = `132.9 MiB`, `gold/` = `273.3 MiB`);
5. `05_athena_gold_comparacao.png` — consultas no Athena sobre `receita_por_categoria` e comparação `eventos_sem_particao` vs. `eventos_por_mes`;
6. `06_terraform_destroy.png` — esvaziamento do bucket + `terraform destroy` concluído (`5 destroyed`).

---

## 2. Custo e dimensionamento

### 2.1 Dimensionamento do AWS Glue Job 4.0

- **Execução no Lab (5M de eventos / `938,7 MiB` em `raw/`):** configurei **`2` workers do tipo `G.1X`** (`1 DPU` por worker = `2 DPUs` totais, `8 vCPUs`, `32 GB RAM` e `128 GB` de disco local). É a menor alocação válida no Glue 4.0, minimiza o consumo de créditos no Learner Lab e foi suficiente para ler `623,7 MiB` de `events.jsonl` + `products.parquet`, executar validação/deduplicação com `--shuffle-partitions 16`, fazer `broadcast join` dos 250 mil produtos e gravar `silver/` (`132,9 MiB`) e `gold/` (`273,3 MiB`) em **190 segundos (`380,0 DPU-segundos`)** sem erros de memória.
- **Cenário em escala de produção (1 TB por base = 4 TB brutos):** manter `2x G.1X` levaria cerca de 9,8 dias contínuos para processar 4 TB. Nesse cenário, dimensiono **`20` workers do tipo `G.2X`** (`2 DPUs` por worker = **`40 DPUs`**, `160 vCPUs`, `640 GB RAM` e maior disco local para *spill* de shuffle na deduplicação `Window.partitionBy("event_id")`), ajustando `spark.sql.shuffle.partitions` para `400–800`.

### 2.2 Estimativa de custo ponta a ponta — cenário de 1 TB por base (4 TB brutos)

#### Fontes de preços públicos (`us-east-1`, consultados em 07/12/2026)

| Serviço AWS (`us-east-1`) | Preço unitário público | Fonte oficial |
|---|---:|---|
| Amazon S3 Standard (primeiros 50 TB/mês) | `$0,023 / GB-mês` | `aws.amazon.com/s3/pricing/` |
| Amazon S3 requisições PUT/COPY/POST/LIST | `$0,005 / 1.000 reqs` | `aws.amazon.com/s3/pricing/` |
| Amazon S3 requisições GET/SELECT | `$0,0004 / 1.000 reqs` | `aws.amazon.com/s3/pricing/` |
| AWS Glue 4.0 ETL e Glue Crawler | `$0,44 / DPU-hora` | `aws.amazon.com/glue/pricing/` |
| AWS Glue Data Catalog (armazenamento e reqs) | Grátis até 1 milhão de objetos e 1 milhão de reqs/mês (`$1,00 / 100k` objetos extras) | `aws.amazon.com/glue/pricing/` |
| Amazon Athena (SQL serverless) | `$5,00 / TB escaneado` (mínimo 10 MB/query) | `aws.amazon.com/athena/pricing/` |

#### Premissas declaradas (ancoradas nas medições reais do Lab)

- **Volume de entrada mensal:** 4 bases × 1 TB (`1.024 GB`) = **`4.096 GB` (`4 TB`)** em `raw/`, retidos por 30 dias.
- **Taxa de compressão `raw -> silver` e `raw -> gold`:** na execução real de 5M, `raw/` (`938,7 MiB`) gerou `silver/` = `132,9 MiB` (**14,16%** de `raw/`) e `gold/` = `273,3 MiB` (**29,12%** de `raw/`, incluindo o par físico duplicado). Aplicando as mesmas razões a `4.096 GB`: `silver/` ≈ **`580 GB`** e `gold/` ≈ **`1.193 GB`**. Total armazenado = **`5.869 GB`**.
- **Tempo de processamento extrapolado:** no Lab, `938,7 MiB` (`0,9167 GiB`) consumiram **`380 DPU-segundos`** (`0,1056 DPU-hora`). Escalando linearmente para `4.096 GiB` (fator `4.468×`): `380 × 4.468 = 1.697.840 DPU-s ≈` **`471,62 DPU-horas`** (~`11,8 h` de relógio em `40 DPUs`).
- **Frequência operacional:** pipeline **incremental diário** (30 execuções/mês processando 1/30 do volume = `136,5 GB/dia`, totalizando os `4 TB` no mês, ou 1 carga mensal equivalente de `471,62 DPU-h`), mais 1 execução diária do Glue Crawler (mínimo faturável de 10 min em `2 DPUs`).
- **Consultas no Athena:** **100 consultas analíticas/mês** filtrando 1 mês de dados sobre a tabela de eventos (`~598 GB` em Parquet Snappy na `gold/`). Na medição real no Athena, a tabela sem partição escaneou `2,808 MiB` de `~136 MiB` (`2,06%` graças a *column pruning* + estatísticas Parquet -> `12,32 GB/query` em escala), enquanto a tabela particionada por `ano_mes` reduziu o scan em **92,01%** (`0,984 GB/query`).

#### Conta aberta por componente (mensal)

| Etapa / Componente | Cálculo detalhado | Custo mensal (USD) | Participação |
|---|---|---:|---:|
| **Processamento (Glue 4.0 ETL)** | `471,62 DPU-h × $0,44/DPU-h` (regime incremental de 4 TB/mês) | **$207,51** | **59,6%** |
| **Armazenamento (S3 Standard)** | `(4.096 + 580 + 1.193) GB = 5.869 GB × $0,023/GB` (`$134,99`) + `100k PUT` (`$0,50`) + `500k GET` (`$0,20`) | **$135,69** | **39,0%** |
| **Catálogo — Glue Crawler** | `30 exec/mês × (10/60 h) × 2 DPUs = 10,0 DPU-h × $0,44/DPU-h` | **$4,40** | **1,3%** |
| **Consultas — Athena (particionado)** | `100 queries × 0,984 GB = 98,4 GB (0,096 TB) × $5,00/TB` | **$0,48** | **0,1%** |
| **Catálogo — Glue Data Catalog** | `4 tabelas + 115 partições` (< 1M objetos/mês, dentro do free tier) | **$0,00** | **0,0%** |
| **Total mensal estimado** | Soma de todas as etapas ponta a ponta | **$348,08** | **100,0%** |

> **Impacto de decisões erradas no mesmo cenário:** (a) rodar o Glue Job em modo **full** (4 TB) todos os dias em vez de incremental elevaria o custo do Glue de `$207,51` para **`$6.225,30/mês`** (30× maior); (b) consultar `eventos_sem_particao` nas 100 queries aumentaria o Athena de `$0,48` para **`$6,02/mês`** (e para **`$292,00/mês`** se as 100 queries fizessem scan completo dos `598 GB` sem filtro/projeção).

### 2.3 O que domina o custo e como reduzir

Os dois componentes dominantes são **AWS Glue ETL (59,6%)** e **Amazon S3 Standard (39,0%)**, respondendo juntos por **98,6%** do orçamento. Para reduzir custos em produção:

1. **Processamento incremental com Glue Job Bookmarks ou Iceberg/Delta:** processar apenas novos arquivos/partições em vez de reprocessar toda a `raw/` e reescrever toda a `gold/`.
2. **S3 Lifecycle na camada `raw/`:** transicionar arquivos brutos com mais de 7–30 dias para S3 Glacier Instant Retrieval (`$0,004/GB-mês`) ou S3 Standard-IA (`$0,0125/GB-mês`), reduzindo o armazenamento de `raw/` em até 82%.
3. **Remover a tabela duplicada de experimento (`eventos_sem_particao`):** em produção, manter apenas `eventos_por_mes` economiza ~`595 GB` de S3 (`-$13,69/mês`) e corta pela metade o tempo de escrita da `gold/` no Glue.
4. **Usar `Flex Execution` do Glue 4.0** (`$0,29/DPU-h` em vez de `$0,44/DPU-h`) para cargas batch tolerantes a variação de janela, reduzindo o custo do Glue em **34%** (`$207,51 -> $136,77/mês`), e substituir o Glue Crawler diário por `MSCK REPAIR TABLE` ou registro direto de partições no próprio job PySpark (`-$4,40/mês`).

---

## 3. Organização física dos dados no Amazon Athena

Comparei exatamente a **mesma tabela** (5.000.000 de eventos válidos enriquecidos com `category` e `brand`, cobrindo 115 meses de `2024-01` a `2033-07`) gravada em duas organizações físicas distintas na camada `gold/`:

- **Organização A (`eventos_sem_particao`):** Parquet Snappy gravado sem particionamento.
- **Organização B (`eventos_por_mes`):** Parquet Snappy particionado fisicamente por `ano_mes` (`repartition("ano_mes").partitionBy("ano_mes")`), gerando 1 arquivo Parquet por partição mensal.

### Consulta executada (idêntica nas duas tabelas)

```sql
SELECT
    category,
    COUNT(*) AS qtd_eventos,
    ROUND(SUM(CASE WHEN event_type = 'purchase' THEN price ELSE 0 END), 2) AS receita
FROM <tabela>
WHERE ano_mes = '2024-06'
GROUP BY category
ORDER BY category ASC;
```

### Resultados medidos no Athena (`us-east-1`, 07/12/2026)

| Organização física | Linhas retornadas | Volume escaneado (`DataScannedInBytes`) | Tempo de execução (`EngineExecutionTimeInMillis`) |
|---|---:|---:|---:|
| `eventos_sem_particao` (Parquet sem partição) | 5 (mesmos valores exatos) | **2.944.078 bytes (`2,808 MiB`)** | **908 ms** |
| `eventos_por_mes` (Parquet particionado por `ano_mes`) | 5 (mesmos valores exatos) | **235.258 bytes (`0,224 MiB`)** | **1.021 ms** |
| **Diferença medida** | Idêntico | **-92,01% de bytes lidos (12,5× menos)** | `+113 ms` (equivalente na casa de 1s) |

*(Teste adicional de metadados: `SELECT COUNT(DISTINCT ano_mes), MIN(ano_mes), MAX(ano_mes) FROM eventos_por_mes` executou com **`0 bytes` escaneados**, resolvendo a consulta diretamente nos metadados de partição do Glue Data Catalog.)*

### Por que essa diferença ocorre

1. **Redução de 92,01% nos bytes escaneados (*Partition Pruning*):** em `eventos_por_mes`, o Athena consulta o Glue Data Catalog, localiza apenas o prefixo `s3://.../gold/eventos_por_mes/ano_mes=2024-06/` (1 de 115 partições) e abre um único arquivo Parquet contendo apenas os 43.200 eventos de junho de 2024. Já em `eventos_sem_particao`, o motor precisa abrir os arquivos Parquet da tabela inteira e ler os cabeçalhos/colunas (`ano_mes`, `category`, `event_type`, `price`) em múltiplos *row groups* para descartar os outros 114 meses.
2. **Por que `eventos_sem_particao` não leu os 136 MiB inteiros:** mesmo sem partição, o formato **Parquet** aplica *column pruning* (ignora `event_id`, `user_id`, `product_id`, `brand`, `ts`, `event_ts`) e usa estatísticas `min/max` nos rodapés dos *row groups* para pular blocos fora do intervalo de `2024-06`. Ainda assim, escaneou **12,5× mais dados** do que a tabela particionada.
3. **Por que o tempo em 5M ficou próximo (`908 ms` vs. `1.021 ms`):** quando o volume lido é pequeno (`< 3 MiB`), o tempo total do Athena é dominado pelo overhead fixo de agendamento distribuído e consulta de metadados de 115 partições no catálogo (~`0,9–1,0 s`). Em escala de centenas de GB ou TB, o *partition pruning* passa a dominar tanto o tempo quanto o custo (`$5,00/TB` escaneado).

---

## 4. IAM de menor privilégio (desenho teórico para produção)

No AWS Academy Learner Lab não é permitido criar roles ou policies IAM, por isso a execução utilizou a `LabRole` pré-existente. Em um ambiente real de produção, o Glue Job e o Glue Crawler receberiam uma role dedicada com **permissões estritamente restritas por prefixo de bucket, banco do catálogo e log group**, sem nenhum `Resource: "*"` desnecessário:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListarBucketApenasPrefixosNecessarios",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::mercadofacil-datalake-prod",
      "Condition": {
        "StringLike": {
          "s3:prefix": ["raw/*", "scripts/*", "silver/*", "quarentena/*", "gold/*", "tmp/*"]
        }
      }
    },
    {
      "Sid": "LeituraSomenteRawEScripts",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": [
        "arn:aws:s3:::mercadofacil-datalake-prod/raw/*",
        "arn:aws:s3:::mercadofacil-datalake-prod/scripts/*"
      ]
    },
    {
      "Sid": "LeituraEscritaCamadasProcessadasETmp",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": [
        "arn:aws:s3:::mercadofacil-datalake-prod/silver/*",
        "arn:aws:s3:::mercadofacil-datalake-prod/quarentena/*",
        "arn:aws:s3:::mercadofacil-datalake-prod/gold/*",
        "arn:aws:s3:::mercadofacil-datalake-prod/tmp/*"
      ]
    },
    {
      "Sid": "CatalogoGlueApenasBancoGold",
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase",
        "glue:GetTable",
        "glue:GetTables",
        "glue:CreateTable",
        "glue:UpdateTable",
        "glue:GetPartition",
        "glue:GetPartitions",
        "glue:BatchCreatePartition",
        "glue:BatchUpdatePartition"
      ],
      "Resource": [
        "arn:aws:glue:us-east-1:<CONTA_PROD>:catalog",
        "arn:aws:glue:us-east-1:<CONTA_PROD>:database/mercadofacil_gold",
        "arn:aws:glue:us-east-1:<CONTA_PROD>:table/mercadofacil_gold/*"
      ]
    },
    {
      "Sid": "LogsExecucaoGlueCloudWatch",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-1:<CONTA_PROD>:log-group:/aws-glue/jobs/*:*"
    }
  ]
}
```

### Justificativa de cada fronteira de privilégio

- **`raw/` e `scripts/` somente leitura (`s3:GetObject`):** impede que um bug no job sobrescreva ou apague dados brutos originais ou altere seu próprio código-fonte no S3.
- **Escrita confinada a `silver/`, `quarentena/`, `gold/` e `tmp/`:** limita o raio de impacto do ETL às camadas derivadas; nenhuma permissão de `s3:DeleteBucket` ou alteração de políticas de acesso é concedida ao runtime.
- **Glue Data Catalog limitado a `mercadofacil_gold`:** impede que o crawler altere bancos de outros times na mesma conta.
- **CloudWatch Logs restrito a `/aws-glue/jobs/*`:** permite observabilidade completa das execuções sem expor leitura ou exclusão de logs de outros serviços.
- **Consumo no Athena (role separada de analistas):** usuários/BI teriam apenas `s3:GetObject` em `gold/`, `s3:PutObject` em `athena-results/` e `glue:Get*` em `mercadofacil_gold`, sem acesso de leitura a `raw/` nem `quarentena/`.
