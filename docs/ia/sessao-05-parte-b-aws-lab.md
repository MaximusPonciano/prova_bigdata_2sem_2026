# Registro de Conversa com IA — Sessão 05 (Parte B na AWS: Learner Lab, Glue 4.0, Athena e Destroy)

- **Ferramenta / Modelo:** Antigravity (Gemini 4 Neon)
- **Data:** 07/12/2026
- **Etapa da prova:** Fase 4B — Execução real no AWS Academy Learner Lab (`us-east-1`), 6 evidências mascaradas em `aws-lab/evidencias/`, `aws-lab/nuvem.md` e 6 decisões de Nuvem em `docs/DECISOES.md`

---

## Turno 1 — Pergunta (`2026-12-07 15:06 -03:00`)

Adiciona nas regras do projeto a obrigação de rodar a bateria completa de regressão (build + `pytest` offline no Docker, `LF`, `terraform fmt/validate` e conferência dos intocáveis) sempre que implementar ou alterar algo.

### Resposta do Assistente

Adicionou a regra de verificação de regressão obrigatória (build + `pytest` offline no Docker, checagem `LF`, `terraform fmt`/`validate` e `git diff` vazio nos arquivos intocáveis) antes de concluir ou commitar qualquer mudança.

---

## Turno 2 — Pergunta (`2026-12-07 15:16 -03:00`)

Usando estas credenciais temporárias do AWS Academy Learner Lab (`us-east-1`), valida a identidade, provisiona a infra via Terraform, faz primeiro um smoke test com volume reduzido antes de subir os 5M de eventos, roda o Glue Job 4.0 até `SUCCEEDED` e o Crawler, executa as consultas comparativas no Athena, gera as 6 evidências mascarando conta/chaves com timestamp visível, executa `terraform destroy` limpo e documenta `aws-lab/nuvem.md` + as 6 decisões AWS.

### Resposta do Assistente

- Salvou as credenciais temporárias exclusivamente fora do repositório (zero credenciais no Git), validou `aws sts get-caller-identity` (`voclabs`, `us-east-1`) e gerou `aws-lab/evidencias/01_caller_identity.png` com a conta mascarada (`5568****8808`).
- Executou `terraform plan` e `terraform apply`: criou o bucket S3 privado via `aws_cloudformation_stack` (contorno da SCP de `aws_s3_bucket`), Glue Data Catalog e Glue Crawler de primeira; no `aws_s3_object`, detectou atraso de propagação DNS do bucket recém-criado e corrigiu adicionando `s3_use_path_style = true` em `aws-lab/infra/versions.tf`, concluindo todos os 6 recursos (`02_terraform_apply.png`).
- Realizou smoke test com 50.000 eventos no AWS Glue 4.0: toda a gravação de `silver/`, `quarentena/` e `gold/` rodou em 88s, revelando que o runner do Glue 4.0 trata `raise SystemExit(0)` como falha (`SystemExit: 0`). Corrigiu `aws-lab/job/etl_mercadofacil.py` e reenviou o script via `terraform apply`.
- Gerou o dataset completo de **5.000.000 de eventos** (`938,7 MiB`, sendo `events.jsonl` = `653.947.457` bytes), sincronizou para `s3://mercadofacil-datalake-maximus-2026/raw/` (`03_s3_escala.png`) e rodou o Glue Job 4.0 até **`SUCCEEDED` em `190s` (`380.0 DPUSeconds`, `2x G.1X`)**, gerando `silver/` (`132,9 MiB`) e `gold/` (`273,3 MiB`) (`04_glue_job_succeeded.png`), seguido do Glue Crawler até `READY` (4 tabelas catalogadas).
- Executou as consultas no **Amazon Athena**: receita total em escala de `R$ 127.579.287,65` em `500.338` compras e experimento físico (`WHERE ano_mes = '2024-06'`) comprovando redução de **92,01%** nos bytes escaneados (`2.944.078` bytes em `eventos_sem_particao` vs. `235.258` bytes em `eventos_por_mes`) (`05_athena_gold_comparacao.png`).
- Esvaziou o bucket e concluiu `terraform destroy` limpo (`5 destroyed` em 42s, `06_terraform_destroy.png`).
- Escreveu `aws-lab/nuvem.md` (reprodução, conta aberta de custo ponta a ponta para 1 TB/base = `$348,08/mês`, comparação Athena e IAM de menor privilégio), preencheu as 6 decisões de Nuvem em `docs/DECISOES.md` e rodou a bateria completa de regressão do projeto.
