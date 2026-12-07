# API de Consulta Local (MercadoFacil)

O estágio `api` expõe os resultados processados da Parte A por meio de um servidor HTTP concorrente (`http.server.ThreadingHTTPServer`), operando em modo **somente leitura** e sem dependência de rede externa ou credenciais AWS.

## 1. Como subir o servidor

### Pré-requisitos de entrada (`--input`)

O diretório informado em `--input` deve conter os 4 arquivos gerados pelos estágios anteriores:

- `revenue_by_category.csv` (saída de `sql`)
- `top_categories.csv` (saída de `dw`)
- `dashboard_dataset.csv` (saída de `viz`)
- `pipeline_summary.json` (saída de `pipeline`)

Se qualquer um desses arquivos estiver ausente, o processo encerra com código de saída diferente de `0`. Os arquivos são carregados uma única vez em memória na inicialização e nunca são modificados pela API.

### Execução dentro do container Docker (offline)

```bash
docker run --rm --network none -p 8000:8000 \
  -v /caminho/dos/resultados:/tmp/out:ro \
  mercadofacil-prova \
  /app/run.sh api --input /tmp/out --port 8000
```

Para publicar a porta no host (acesso do navegador ou `curl` na máquina local), remova `--network none` mantendo `-p 8000:8000`. O servidor escuta em `0.0.0.0` em primeiro plano na porta informada (padrão `8000`) e responde `GET /health` em cerca de `111 ms` (muito abaixo do limite de 30s).

### Comando direto

```bash
./run.sh api --input <diretorio_de_resultados> [--port 8000]
```

## 2. Contrato dos endpoints

Todas as respostas usam `Content-Type: application/json; charset=utf-8` com chaves ordenadas (`sort_keys=True`).

| Método e rota | Status | Descrição |
|---|---|---|
| `GET /health` | `200` | Verifica se o serviço está pronto (`{"status": "ok"}`). |
| `GET /receita-por-categoria` | `200` | Lista de `{"category": str, "revenue": "0.00"}` ordenada por `category` crescente. |
| `GET /receita-por-categoria/{categoria}` | `200` / `404` | Objeto `{"category": str, "revenue": "0.00"}` da categoria informada, ou `404` se não existir. |
| `GET /top-categorias` | `200` | Conteúdo de `dashboard_dataset.csv`: lista de `{"category": str, "pct_share": "0.00", "rank": int, "revenue": "0.00"}` ordenada por `rank` crescente. |
| `GET /resumo` | `200` | Conteúdo completo de `pipeline_summary.json`. |

### Regras de tipagem e erros

- Em `GET /top-categorias`, `rank` é **inteiro**, enquanto `revenue` e `pct_share` são **strings com exatamente 2 casas decimais** (ex.: `"885.52"`, `"48.76"`).
- **Caminho ou categoria inexistente (`404 Not Found`):** retorna JSON no formato `{"erro": "<mensagem>"}`.
- **Método não permitido (`405 Method Not Allowed`):** chamadas `POST`, `PUT`, `DELETE`, `PATCH`, `OPTIONS` ou `HEAD` em rotas conhecidas retornam `405`, cabeçalho `Allow: GET` e corpo `{"erro": "<mensagem>"}`.

## 3. Exemplos reais de requisição e resposta (amostra)

### `GET /health`

```bash
curl -i http://localhost:8000/health
```

```json
{"status": "ok"}
```

### `GET /receita-por-categoria`

```bash
curl -s http://localhost:8000/receita-por-categoria
```

```json
[
  {"category": "eletronicos", "revenue": "679.58"},
  {"category": "livros", "revenue": "885.52"},
  {"category": "moda", "revenue": "251.16"}
]
```

### `GET /receita-por-categoria/{categoria}`

```bash
curl -s http://localhost:8000/receita-por-categoria/livros
```

```json
{"category": "livros", "revenue": "885.52"}
```

Categoria inexistente (`404`):

```bash
curl -i http://localhost:8000/receita-por-categoria/inexistente
```

```json
{"erro": "Categoria 'inexistente' nao encontrada."}
```

### `GET /top-categorias`

```bash
curl -s http://localhost:8000/top-categorias
```

```json
[
  {"category": "livros", "pct_share": "48.76", "rank": 1, "revenue": "885.52"},
  {"category": "eletronicos", "pct_share": "37.42", "rank": 2, "revenue": "679.58"},
  {"category": "moda", "pct_share": "13.83", "rank": 3, "revenue": "251.16"}
]
```

### `GET /resumo`

```bash
curl -s http://localhost:8000/resumo
```

```json
{
  "categorias_ranqueadas": ["livros", "eletronicos", "moda"],
  "event_counts": {"add_to_cart": 14, "purchase": 6, "view": 40},
  "ml_accuracy": 0.9444,
  "products_por_categoria": {"eletronicos": 4, "livros": 3, "moda": 3},
  "sentiment_counts": {"neg": 10, "neu": 3, "pos": 2},
  "top_category": "livros",
  "usuarios_com_receita": 6
}
```

### Erros de rota (`404`) e método (`405`)

```bash
curl -i http://localhost:8000/rota-invalida
# HTTP/1.0 404 Not Found
# {"erro": "Rota '/rota-invalida' nao encontrada."}

curl -i -X POST http://localhost:8000/health
# HTTP/1.0 405 Method Not Allowed
# Allow: GET
# {"erro": "Metodo POST nao permitido para '/health'."}
```

## 4. Verificação automatizada

Os testes da API estão em `tests/test_bloco3_api.py` (`test_api_todos_endpoints_erros_e_concorrencia`), validando os 5 endpoints, a tipagem de `rank`/`revenue`/`pct_share`, a ordenação das chaves JSON, os status `404` e `405` com `{"erro": "..."}` e 20 requisições simultâneas distribuídas em 8 threads.
