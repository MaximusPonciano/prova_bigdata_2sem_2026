# Fundamentos de Big Data — MercadoFacil

Este documento fundamenta o cenário da MercadoFacil a partir de medições reais da amostra (`data/amostra/`) e do volume em escala (`aws-lab/data/escala/`), detalha a estratégia de escalabilidade, analisa riscos éticos e de privacidade à luz da LGPD e apresenta o dimensionamento teórico de armazenamento em HDFS.

## 1. Características de Big Data na MercadoFacil

Nem todo problema com dados variados exige tecnologia distribuída pelo volume bruto isolado, mas a combinação das dimensões abaixo caracteriza o cenário da MercadoFacil como um problema de Big Data:

### 1.1 Volume

- **Amostra (`data/amostra/`):** `60` eventos em `events.jsonl` (`7.790 B`) e `events.parquet` (`5.798 B`), `10` produtos (`1.488 B` em JSON), `15` avaliações (`1.787 B`), `10` títulos (`225 B`) e `60` linhas em `features.parquet` (`6.009 B`). Total da amostra: ~`26 KB`.
- **Escala (`seed=42`, `5.000.000` eventos):** o mesmo gerador materializa **`938,7 MiB`** (`~984,3 MB`) distribuídos em `7` arquivos (`events.jsonl` = `653.947.457 B`, `reviews.jsonl` = `150.439.717 B`, `events.parquet` = `88.883.519 B`, `features.parquet` = `48.040.028 B`, `products.json` = `35.255.819 B`, `titles.txt` = `5.231.908 B`, `products.parquet` = `2.458.079 B`).
- **Impacto prático:** na amostra, os dados cabem em um único processo Python; em escala de 5M de eventos (e projeções de 1 TB/base = 4 TB brutos avaliadas em `aws-lab/nuvem.md`), um único arquivo `events.jsonl` já supera 650 MB em texto puro, exigindo processamento distribuído (PySpark / AWS Glue 4.0) e armazenamento colunar compactado (`silver/` reduziu `events` + `products` para `132,9 MiB` em Parquet Snappy).

### 1.2 Variedade

O pipeline precisa ingerir e cruzar **quatro formatos e naturezas de dados distintas**:
1. **Eventos semiestruturados sequenciais (`events.jsonl`):** 6 campos (`event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts`) em JSON Lines;
2. **Catálogo documental (`products.json`):** array JSON hierárquico/extensível (`250.000` documentos em escala em 5 categorias e 5 marcas);
3. **Texto livre (`titles.txt` e `reviews.jsonl`):** `750.000` tokens em títulos (`18` únicos em escala) e `1.250.000` avaliações textuais associadas a `rating` de `1` a `5`;
4. **Dados colunares tipados e vetorizados (`*.parquet`):** tabelas otimizadas com compressão Snappy (`events.parquet` é **86,4% menor** que `events.jsonl` em escala: `88,9 MB` vs. `653,9 MB`).

### 1.3 Velocidade

- Os eventos seguem uma linha temporal contínua com passo de `60s` (`ts` a partir de `2024-01-01T00:00:00Z`), cobrindo `1 hora` na amostra (`60` eventos) e **`115 meses`** (`2024-01` a `2033-07`) nos `5.000.000` de eventos.
- Em operação real de marketplace, cliques (`view`: `60,04%` em escala), adições ao carrinho (`add_to_cart`: `29,95%`) e compras (`purchase`: `10,01%`) chegam continuamente em fluxo (modelado no estágio `stream` com Spark Structured Streaming), exigindo janela de ingestão desacoplada das consultas analíticas.

### 1.4 Veracidade e Valor

- **Veracidade:** dados brutos de e-commerce estão sujeitos a linhas JSON malformadas, campos nulos, tipos trocados, eventos fora do domínio (`view`, `add_to_cart`, `purchase`), preços negativos/nulos e duplicatas de `event_id` por retentativas de rede. Por isso a camada `silver/` aplica 6 regras de qualidade e isola rejeitados em `quarentena/` com `motivo_rejeicao`.
- **Valor:** o cruzamento dos dados brutos gera **R$ 127.579.287,65** em receita mapeada sobre `500.338` compras em escala (e `R$ 1.816,26` na amostra), funil por categoria/mês, análise de sentimento em reviews e API local de consulta.

*(Justificativa das métricas escolhidas: usamos contagem de registros, tamanho exato em bytes e taxa de compressão para Volume/Variedade; cadência temporal e distribuição de eventos para Velocidade; regras de rejeição em quarentena e receita/conversão para Veracidade/Valor, pois todas são mensuráveis diretamente nos arquivos do repositório e nos logs do Glue/Athena.)*

## 2. Estratégia de escalabilidade e trade-offs

A arquitetura adota **escalabilidade horizontal (scale-out) desacoplada entre armazenamento e computação**:

- **Armazenamento distribuído em Object Storage (Amazon S3):** escala automaticamente em capacidade e taxa de transferência sem dimensionar discos fixos, separando `raw/`, `silver/`, `quarentena/` e `gold/` em Parquet Snappy particionado por `ano_mes`.
- **Computação elástica stateless (PySpark / AWS Glue 4.0 + Amazon Athena):** no processamento em lote, o Glue escala adicionando workers (`2x G.1X` para 5M em `190s`, extrapolável para `20x G.2X` em 4 TB); nas consultas SQL, o Athena escala sob demanda lendo apenas as colunas e partições necessárias (`-92,01%` de bytes escaneados com partição `ano_mes`).
- **Serviço de leitura em memória (API local):** na Parte A, a API carrega apenas os 4 artefatos já agregados em memória (`ThreadingHTTPServer`), evitando recalcular joins pesados a cada requisição HTTP.

### Trade-offs assumidos

| Escolha | Ganho | Custo / Limitação |
|---|---|---|
| **Scale-out com Spark/Glue em vez de scale-up em máquina única** | Processa de MBs a TBs sem reescrever a lógica (`etl_mercadofacil.py`). | Overhead fixo de JVM/cluster (~60–90s de partida no Glue) torna o Spark mais lento e caro que Python/DuckDB em bases pequenas (< 100 MB). |
| **Armazenamento em múltiplas camadas (`raw`, `silver`, `gold`)** | Permite reprocessamento seguro e auditoria em quarentena. | Multiplica o espaço ocupado no S3 (`raw + silver + gold`), exigindo políticas de Lifecycle/expiração. |
| **Particionamento mensal (`ano_mes`) em Parquet** | Corta em 92% os bytes escaneados em filtros mensais no Athena. | Consultas sem filtro de data varrem todas as 115 partições; particionamento diário criaria milhares de arquivos pequenos (*small files*). |

## 3. Riscos éticos e de privacidade (LGPD)

Mesmo sem nomes ou CPFs explícitos na base atual, os dados da MercadoFacil possuem riscos relevantes sob a **Lei Geral de Proteção de Dados (LGPD — Lei nº 13.709/2018)**:

### 3.1 Campos sensíveis e riscos identificados

- **`user_id` (`1000` a `1049`) + `ts` + `product_id` + `price` (`events.jsonl`):** constituem **dados pessoais indiretos (pseudonimizados)** nos termos do Art. 5º, I e III, e Art. 12 da LGPD. Como o domínio de `user_id` tem apenas 50 usuários em 5M de eventos (~100 mil eventos por usuário), o histórico temporal permite traçar perfil comportamental preciso e reidentificar o titular ao cruzar com pedidos ou logs de acesso.
- **`text` e `rating` (`reviews.jsonl`):** texto livre escrito por clientes pode conter dados pessoais inseridos espontaneamente (nomes, telefones, endereços, relatos de saúde/preferências) e alimentar vieses em modelos de NLP ou ranqueamento.
- **Uso de `user_bucket` no modelo de `ml`:** usar identificadores ou buckets de usuário para prever conversão pode gerar discriminação comercial (preços ou ofertas diferenciadas por perfil histórico) se aplicado sem governança.

### 3.2 Medidas técnicas e organizacionais adotadas

1. **Minimização e pseudonimização (`Art. 6º, III`):** a camada `gold/` expõe apenas agregações por categoria e mês (`receita_por_categoria`, `funil_categoria_mes`) e a API local não expõe `user_id` em nenhum endpoint.
2. **Controle de acesso por menor privilégio e bloqueio público:** bucket S3 com `PublicAccessBlockConfiguration` total, criptografia em repouso (`AES256`) e política IAM teórica restringindo analistas/BI apenas à camada `gold/` (sem acesso a `raw/` nem `quarentena/`).
3. **Retenção e descarte (`Art. 15 e 16`):** uso de prefixo `quarentena/` isolado com expiração planejada via S3 Lifecycle, além de limpeza obrigatória (`terraform destroy` + esvaziamento) no ambiente acadêmico.
4. **Proibição de versionamento de dados em escala e credenciais:** `aws-lab/data/`, `*.tfvars` e tokens ficam fora do Git via `.gitignore`.

## 4. HDFS — Dimensionamento de blocos e espaço bruto em escala

Para estimar quanto o arquivo `events.jsonl` em escala (`5.000.000` de eventos) ocuparia em um cluster Hadoop HDFS tradicional, consideramos os parâmetros padrão do enunciado: **tamanho de bloco de `128 MB`** e **fator de replicação `3`**, medindo exatamente o tamanho real do arquivo gerado em `aws-lab/data/escala/events.jsonl`:

- **Tamanho real medido de `events.jsonl` (5M eventos):** **`653.947.457 bytes`** (`~623,66 MiB` em base binária `1024^2`, ou `653,95 MB` em base decimal `1000^2`).

### 4.1 Cálculo completo (base binária padrão HDFS: `128 MiB = 134.217.728 bytes`)

1. **Quantidade de blocos lógicos:**
   $$\text{Blocos} = \left\lceil \frac{653.947.457\text{ bytes}}{134.217.728\text{ bytes/bloco}} \right\rceil = \left\lceil 4,87229 \right\rceil = \mathbf{5\text{ blocos}}$$
   - Distribuição física: **4 blocos cheios** de `128 MiB` (`134.217.728 B` cada = `536.870.912 B`) + **1 bloco final** com o restante (`117.076.545 B` ≈ `111,65 MiB`).
   - *(Nota: considerando base decimal `128 MB = 128.000.000 B`, seriam `ceil(653.947.457 / 128.000.000) = ceil(5,10896) = 6 blocos`.)*

2. **Total de réplicas de blocos no cluster (fator de replicação `3`):**
   $$\text{Réplicas de bloco} = 5\text{ blocos} \times 3 = \mathbf{15\text{ blocos físicos}}$$

3. **Espaço bruto consumido no HDFS:**
   - O HDFS aloca espaço pelo tamanho real de cada bloco (não desperdiça os ~16,35 MiB não usados do último bloco):
   $$\text{Espaço bruto} = 653.947.457\text{ bytes} \times 3 = \mathbf{1.961.842.371\text{ bytes}} \approx \mathbf{1.870,96\text{ MiB}} \approx \mathbf{1,83\text{ GiB}}\text{ (ou }1,96\text{ GB)}$$

### 4.2 O que cada parâmetro garante

- **Bloco de `128 MB`:** define a unidade mínima de particionamento e paralelismo de leitura. Um arquivo grande é dividido em fatias independentes espalhadas pelos DataNodes, permitindo que 5 tarefas *Map* (uma por bloco) leiam o arquivo em paralelo sem gargalo de disco em um único nó, ao mesmo tempo em que mantém o volume de metadados na RAM do NameNode baixo (muito menor do que blocos de 4 KB de sistemas de arquivos comuns) e amortiza o tempo de *seek* de disco frente à transferência sequencial.
- **Fator de replicação `3`:** garante **tolerância a falhas e alta disponibilidade** — o cluster suporta a queda simultânea de até **2 DataNodes** (ou de 1 rack inteiro, já que a política padrão *rack-aware* grava 2 cópias no mesmo rack e 1 em rack distinto) sem perda de dados nem interrupção de leitura. Além disso, melhora a **localidade de dados (*data locality*)**, pois o escalonador (YARN) tem 3 nós candidatos para rodar a tarefa de processamento diretamente onde o bloco já está armazenado, evitando tráfego de rede.
