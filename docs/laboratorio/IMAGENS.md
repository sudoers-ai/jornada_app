# Imagens que cada curso baixa

Levantamento de 23/12/2026, a partir dos `docker-compose.yml` publicados no GitHub (branch principal de cada repositório).

**Como ler**

- **Hub**: imagens do Docker Hub. Só elas contam no limite e só elas passam pelo espelho.
- **Fora**: imagens do ghcr.io (Liga) e do quay.io (Debezium). Não contam no limite do Docker Hub.
- **Download**: tamanho compactado, plataforma Intel/AMD, contando uma vez as camadas repetidas. No disco ocupa mais.
- **30 alunos**: downloads no Docker Hub que uma turma de 30 faria, todos na mesma internet e sem nada instalado. O limite sem conta é 100.
- A faixa (ex.: 30 a 60) existe porque a documentação conta 1 download por imagem e por plataforma, mas no Docker 29 com o armazenamento novo vimos 1 ou 2 por imagem nova (medição feita com outros downloads possíveis na mesma internet, então pode estar para mais).
- Os números contam **todas** as imagens do curso, inclusive as de etapas opcionais (pior caso).

## Por curso

| Curso | Imagens do Hub | Imagens de fora | Download do Hub (GB) | Download total (GB) | 30 alunos (downloads no Hub) | 30 alunos (GB) |
|---|---|---|---|---|---|---|
| jornada_primeiros_passos | nenhuma | nenhuma | 0 | 0 | 0 | 0 |
| jornada_sql_do_zero | pgvector/pgvector:pg16 | nenhuma | 0,17 | 0,17 | 30 a 60 | 5 |
| jornada_python_do_zero | nenhuma | nenhuma | 0 | 0 | 0 | 0 |
| jornada_linux_do_zero | nenhuma | liga-linux | 0 | 0,07 | 0 | 2 |
| jornada_dados | apache/kafka:3.9.0, bitnamilegacy/spark:3.5.3, pgsty/minio, pgvector/pgvector:pg16 | liga-airflow, liga-dados:v1-padrao-2026-09, debezium/connect:2.7.3.Final | 1,46 | 2,65 | 120 a 240 | 80 |
| jornada_dados_modelagem | metabase/metabase:v0.52.6, pgvector/pgvector:pg16 | liga-base, liga-dados:v1-padrao-2026-09 | 0,74 | 0,99 | 60 a 120 | 30 |
| jornada_dados_governanca | pgvector/pgvector:pg16 | liga-base, liga-dados:v1-padrao-2026-09 | 0,17 | 0,43 | 30 a 60 | 13 |
| jornada_dados_cloud | pgsty/minio | liga-base, liga-dados:v1-crescimento-2026-12 | 0,05 | 0,32 | 30 a 60 | 10 |
| jornada_dados_python | pgvector/pgvector:pg16 | liga-base, liga-jupyter | 0,17 | 0,69 | 30 a 60 | 21 |
| jornada_dados_spark | nenhuma | liga-dados:v1-padrao-2026-09, liga-spark | 0 | 1,05 | 0 | 32 |
| jornada_dados_lakehouse | pgsty/minio, pgvector/pgvector:pg16 | liga-dados:v1-padrao-2026-09, liga-jupyter | 0,23 | 0,75 | 60 a 120 | 22 |
| jornada_dados_nosql | cassandra:5.0, clickhouse/clickhouse-server:24.8, metabase/metabase:v0.52.6, mongo-express:1.0.2, mongo:7, neo4j:5-community, redis:7-alpine | liga-base, liga-dados:v1-padrao-2026-09 | 1,60 | 1,85 | 210 a 420 | 56 |
| jornada_dados_ingestao | nenhuma | liga-base, liga-dados:v1-padrao-2026-09 | 0 | 0,25 | 0 | 8 |
| jornada_dados_microsservicos | apache/kafka:3.9.0, pgvector/pgvector:pg16 | liga-base, liga-dados:v1-padrao-2026-09 | 0,39 | 0,64 | 60 a 120 | 19 |
| jornada_dados_streaming | apache/kafka:3.9.0, pgvector/pgvector:pg16 | liga-base, liga-dados:v1-padrao-2026-09, debezium/connect:2.7.3.Final | 0,39 | 1,36 | 60 a 120 | 41 |
| jornada_dados_dataops | grafana/grafana:11.4.0, pgvector/pgvector:pg16, prom/prometheus:v3.1.0, prom/statsd-exporter:v0.26.1 | liga-airflow | 0,43 | 0,90 | 120 a 240 | 27 |
| jornada_dados_rag | pgvector/pgvector:pg16 | liga-dados:v1-padrao-2026-09, liga-ia | 0,17 | 1,80 | 30 a 60 | 54 |
| jornada_dados_capstone | pgvector/pgvector:pg16 | liga-base, liga-dados:v1-padrao-2026-09 | 0,17 | 0,43 | 30 a 60 | 13 |
| jornada_dados_modelagem_ds | pgvector/pgvector:pg16 | liga-dados:v1-padrao-2026-09, liga-jupyter | 0,17 | 0,69 | 30 a 60 | 21 |
| jornada_dados_ds_fundamentos | nenhuma | liga-dados:v1-padrao-2026-09, liga-jupyter | 0 | 0,52 | 0 | 16 |
| jornada_dados_ds_estatistica | nenhuma | liga-dados:v1-padrao-2026-09, liga-jupyter | 0 | 0,52 | 0 | 16 |
| jornada_dados_ds_eda | pgvector/pgvector:pg16 | liga-dados:v1-padrao-2026-09, liga-jupyter | 0,17 | 0,69 | 30 a 60 | 21 |
| jornada_dados_ds_ia_analytics | pgvector/pgvector:pg16 | liga-ia, liga-ollama | 0,17 | 4,40 | 30 a 60 | 132 |
| jornada_dados_ds_storytelling | pgvector/pgvector:pg16 | liga-jupyter | 0,17 | 0,69 | 30 a 60 | 21 |
| jornada_dados_ds_escala | nenhuma | liga-dados:v1-padrao-2026-09, liga-spark | 0 | 1,05 | 0 | 32 |
| jornada_dados_ds_cloud | pgsty/minio | liga-jupyter | 0,05 | 0,57 | 30 a 60 | 17 |
| jornada_dados_ds_plataformas | nenhuma | liga-dados:v1-padrao-2026-09, liga-spark | 0 | 1,05 | 0 | 32 |
| jornada_dados_ds_python | nenhuma | liga-jupyter | 0 | 0,52 | 0 | 16 |
| jornada_dados_ml | pgvector/pgvector:pg16 | liga-dados:v1-padrao-2026-09, liga-jupyter | 0,17 | 0,69 | 30 a 60 | 21 |
| jornada_dados_ds_deep_learning | nenhuma | liga-ia | 0 | 1,62 | 0 | 49 |
| jornada_dados_ds_series_temporais | nenhuma | liga-dados:v1-historico-2020, liga-jupyter | 0 | 0,52 | 0 | 16 |
| jornada_dados_mlops | grafana/grafana:11.4.0, nginx:1.27, pgvector/pgvector:pg16, prom/prometheus:v3.1.0 | liga-dados:v1-padrao-2026-09, liga-jupyter | 0,49 | 1,01 | 120 a 240 | 30 |
| jornada_dados_ds_capstone | pgvector/pgvector:pg16 | liga-dados:v1-crescimento-2026-12, liga-jupyter | 0,17 | 0,70 | 30 a 60 | 21 |
| database_engineer | postgres:17, postgres:18 | nenhuma | 0,31 | 0,31 | 60 a 120 | 9 |
| database_engineer_banco | pgvector/pgvector:pg16 | nenhuma | 0,17 | 0,17 | 30 a 60 | 5 |
| system_design_banco | nenhuma | liga-python | 0 | 0,05 | 0 | 1 |
| jornada_dados_sql | postgres:16 | nenhuma | 0,17 | 0,17 | 30 a 60 | 5 |
| liga_sudoers | apache/hop-web:2.18.1, metabase/metabase:v0.65.7.4, postgres:14, postgres:18, python:3.11-slim | nenhuma | 3,03 | 3,03 | 150 a 300 | 91 |

## Quantos alunos cabem no limite

Sem conta e sem espelho, na mesma internet, dentro de uma janela do limite:

| Imagens do Hub no curso | Alunos que instalam antes do bloqueio |
|---|---|
| 0 | todos |
| 1 | entre 50 e 100 |
| 2 | entre 25 e 50 |
| 4 | entre 12 e 25 |
| 5 | entre 10 e 20 |
| 7 | entre 7 e 14 |

Se os alunos já usaram o Docker Hub na mesma hora (outro curso, outra turma), cabem menos.

## Por trilha (união das imagens)

| Trilha | Imagens do Hub | Imagens ao todo | Download total (GB) |
|---|---|---|---|
| Fundamentos | 1 | 2 | 0,25 |
| Jornada Data Engineer | 14 | 22 | 6,68 |
| Jornada Analytics Engineer | 8 | 13 | 4,00 |
| Jornada Data Analyst | 1 | 5 | 4,41 |
| Jornada Data Scientist | 5 | 12 | 5,32 |
| Jornada Machine Learning | 4 | 8 | 2,12 |
| Jornada DBRE | 10 | 13 | 2,30 |
| Mais laboratórios | 6 | 6 | 3,17 |
| **Todos os cursos** | 22 | 34 | 12,70 |

## Por imagem

| Imagem | De onde | Download (MB) | No espelho mirror.gcr.io em 23/12 | Cursos que usam |
|---|---|---|---|---|
| `apache/hop-web:2.18.1` | docker.io | 1851 | sim (todas as camadas) | 1 |
| `apache/kafka:3.9.0` | docker.io | 218 | sim (todas as camadas) | 3 |
| `bitnamilegacy/spark:3.5.3` | docker.io | 1018 | sim (todas as camadas) | 1 |
| `cassandra:5.0` | docker.io | 168 | sim (todas as camadas) | 1 |
| `clickhouse/clickhouse-server:24.8` | docker.io | 179 | sim (todas as camadas) | 1 |
| `grafana/grafana:11.4.0` | docker.io | 133 | sim (todas as camadas) | 2 |
| `metabase/metabase:v0.52.6` | docker.io | 566 | sim (todas as camadas) | 2 |
| `metabase/metabase:v0.65.7.4` | docker.io | 831 | sim (todas as camadas) | 1 |
| `mongo-express:1.0.2` | docker.io | 59 | sim (todas as camadas) | 1 |
| `mongo:7` | docker.io | 301 | sim (todas as camadas) | 1 |
| `neo4j:5-community` | docker.io | 339 | sim (todas as camadas) | 1 |
| `nginx:1.27` | docker.io | 72 | sim (todas as camadas) | 1 |
| `pgsty/minio:RELEASE.2026-08-04T00-00-00Z` | docker.io | 55 | sim (todas as camadas) | 4 |
| `pgvector/pgvector:pg16` | docker.io | 171 | sim (todas as camadas) | 19 |
| `postgres:14` | docker.io | 163 | sim (todas as camadas) | 1 |
| `postgres:16` | docker.io | 166 | sim (todas as camadas) | 1 |
| `postgres:17` | docker.io | 167 | sim (todas as camadas) | 1 |
| `postgres:18` | docker.io | 169 | sim (todas as camadas) | 2 |
| `prom/prometheus:v3.1.0` | docker.io | 117 | sim (todas as camadas) | 2 |
| `prom/statsd-exporter:v0.26.1` | docker.io | 10 | sim (todas as camadas) | 1 |
| `python:3.11-slim` | docker.io | 46 | sim (todas as camadas) | 1 |
| `redis:7-alpine` | docker.io | 16 | sim (todas as camadas) | 1 |
| `ghcr.io/sudoers-ai/liga-airflow:2027.1` | ghcr.io | 472 | não se aplica | 2 |
| `ghcr.io/sudoers-ai/liga-base:2027.1` | ghcr.io | 251 | não se aplica | 9 |
| `ghcr.io/sudoers-ai/liga-dados:v1-crescimento-2026-12` | ghcr.io | 11 | não se aplica | 2 |
| `ghcr.io/sudoers-ai/liga-dados:v1-historico-2020` | ghcr.io | 2 | não se aplica | 1 |
| `ghcr.io/sudoers-ai/liga-dados:v1-padrao-2026-09` | ghcr.io | 3 | não se aplica | 19 |
| `ghcr.io/sudoers-ai/liga-ia:2027.1` | ghcr.io | 1624 | não se aplica | 3 |
| `ghcr.io/sudoers-ai/liga-jupyter:2027.1` | ghcr.io | 518 | não se aplica | 13 |
| `ghcr.io/sudoers-ai/liga-linux:2027.1` | ghcr.io | 75 | não se aplica | 1 |
| `ghcr.io/sudoers-ai/liga-ollama:2027.1` | ghcr.io | 2609 | não se aplica | 1 |
| `ghcr.io/sudoers-ai/liga-python:2027.1` | ghcr.io | 48 | não se aplica | 1 |
| `ghcr.io/sudoers-ai/liga-spark:2027.1` | ghcr.io | 1049 | não se aplica | 3 |
| `quay.io/debezium/connect:2.7.3.Final` | quay.io | 718 | não se aplica | 2 |

## O que se baixa depois da instalação

- **jornada_dados_nosql**: o `make instalar` só baixa os dados e monta a caixa de ferramentas. Cada banco (MongoDB, Redis, Neo4j, Cassandra, ClickHouse, Metabase) é baixado na aula em que sobe. É o curso que mais pega a turma de surpresa.
- **jornada_dados_mlops**: nginx, Grafana e Prometheus entram só em etapas mais adiante. O chamado j3 monta uma imagem a partir de `python:3-slim` (Hub), que não entra no pendrive do `levar_imagens.sh`.
- **jornada_dados_streaming**: o Debezium (quay.io) só na parte de CDC.
- **jornada_dados_ds_ia_analytics**: os modelos de IA já vêm dentro da imagem `liga-ollama`. Não há outro download.
- Cursos que montam imagens no computador também baixam bibliotecas Python da internet (não contam no limite do Docker).
- Se o `make instalar` falhar, alguns cursos tentam montar as imagens da Liga a partir de `ferramentas/familia/`, que usa `apache/airflow`, `ollama/ollama`, `debian` e `python` (mais downloads no Hub). Estas não estão somadas acima.
