# Decisões técnicas

Registro das decisões técnicas tomadas em cada componente da plataforma de dados da MercadoFacil, sustentadas por fatos e medições reais dos dados da amostra (`data/amostra/`) e da execução em escala.

## Ambiente e Dockerfile

- **Problema:** garantir que os 11 estágios da Parte A, a suíte `pytest` e o teste local do job PySpark da Parte B rodem em Linux sem acesso à internet (`docker run --rm --network none`), com Python 3.10, JDK 17 e as versões exatas de `requirements.txt`, eliminando incompatibilidades de desenvolvimento no Windows (como `CRLF` e ausência de bit executável).
- **Escolha:** imagem baseada em `python:3.10-slim-bookworm` com `openjdk-17-jre-headless` e `procps` instalados via `apt-get`, `JAVA_HOME` apontando para symlink estável `/usr/lib/jvm/default-java`, `SPARK_LOCAL_IP=127.0.0.1` (também reforçado em `run.sh`), instalação pinada de `requirements.txt` (`pyspark==3.5.1`, `numpy==1.26.4`, `pandas==2.2.2`, `pyarrow==15.0.2`, `scikit-learn==1.4.2`, `pytest==8.2.2`, `hypothesis==6.168.0`), `COPY` seletivo combinado com `.dockerignore` e `.gitattributes` fixando `eol=lf` em `run.sh`, `*.sh` e `*.py`. O `run.sh` resolve sua raiz por `BASH_SOURCE[0]` sem alterar o `pwd` do chamador.
- **Alternativas consideradas:** (1) usar `python:3.10-slim` sem fixar a suíte Debian (`bookworm`), o que quebra quando a tag migra para Debian Trixie e remove `openjdk-17-jre-headless`; (2) partir de uma imagem oficial do Apache Spark (`apache/spark`) e adicionar Python 3.10 e bibliotecas científicas; (3) incluir `matplotlib` no `Dockerfile` para gerar os gráficos da Parte C dentro do container.
- **Por que a escolha:** `python:3.10-slim-bookworm` oferece exatamente o Python 3.10 exigido pelo enunciado e mantém o pacote oficial `openjdk-17-jre-headless` estável nos repositórios Bookworm. Durante a validação em `docker run --rm --network none`, o Spark falhou inicialmente com `UnknownHostException` porque o modo `--network none` não registra o hostname do container em `/etc/hosts`; fixar `SPARK_LOCAL_IP=127.0.0.1` resolveu a inicialização 100% offline. O `COPY` seletivo + `.dockerignore` evita embutir `.git/`, `aws-lab/data/` e artefatos locais, e manter `matplotlib` no host preserva aderência estrita ao `requirements.txt`. Não alterar o `pwd` dentro do `run.sh` permite passar caminhos relativos de `--input` e `--output` a partir de qualquer diretório (ex.: `-w /tmp`).
- **Limitações e riscos:** instalar `pyspark==3.5.1` (wheel de ~317 MB) junto ao OpenJDK 17 e bibliotecas científicas gera uma imagem de 1,81 GB (medida em `docker images`), e o Spark dentro do container roda em modo `local[*]` compartilhando memória do driver. Além disso, o PySpark 3.5.1 local é mais novo que o Spark 3.3 do AWS Glue 4.0, exigindo cuidado para não usar APIs exclusivas da série 3.4/3.5 no job `aws-lab/job/`.
- **O que mudaria em outro cenário:** em produção com múltiplos serviços independentes, eu separaria imagens menores por papel (uma imagem Python slim sem JVM para `api`, `ml` e `nlp`, outra dedicada a jobs Spark com cache de dependências em build multi-stage) e usaria um gerenciador de lockfile com hashes (`uv` ou `pip --require-hashes`) para integridade criptográfica das dependências.

## wordcount
*(A preencher na Fase 3)*

## stream
*(A preencher na Fase 3)*

## NoSQL
*(A preencher na Fase 3)*

## RDD
*(A preencher na Fase 3)*

## SQL
*(A preencher na Fase 3)*

## ML
*(A preencher na Fase 3)*

## NLP
*(A preencher na Fase 3)*

## DW
*(A preencher na Fase 3)*

## visualização
*(A preencher na Fase 3)*

## pipeline integrado
*(A preencher na Fase 3)*

## api
*(A preencher na Fase 3)*

## Nuvem (AWS)
*(A preencher na Fase 4: alternativa ao bucket S3 bloqueado, propósito de `raw`/`silver`/`gold`, regras de validação da silver e quarentena, escolha das tabelas gold, tipo e número de workers do Glue Job, organização física comparada no Athena)*
