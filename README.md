# API de Rastreamento de Indicadores Econômicos

Sistema para armazenamento, consulta e comparação de cotações históricas e atuais de indicadores econômicos brasileiros. Voltado para o setor financeiro e de controladoria.

## Indicadores Suportados

| Código | Descrição | Fonte | Frequência |
|--------|-----------|-------|------------|
| `DOLAR` | Dólar dos EUA (PTAX) | BCB OLINDA | Diária |
| `EURO` | Euro (PTAX) | BCB OLINDA | Diária |
| `INCC` | Índice Nacional de Custo da Construção | BCB SGS | Mensal |
| `IPA_DI` | Índice de Preços ao Atacado | BCB SGS | Mensal |

## Stack

- **Python 3.13+**
- **FastAPI** — Framework web async de alta performance
- **SQLAlchemy 2.0** — ORM com tipos `Numeric(18,6)` para precisão financeira
- **SQLite** — Banco local (fácil troca para PostgreSQL alterando `DATABASE_URL`)
- **APScheduler** — Agendamento automático de sincronização diária (13:00 seg-sex)
- **Chart.js** — Dashboard com gráficos interativos

## Estrutura do Projeto

```
indices economicos/
├── app/
│   ├── database/
│   │   └── connection.py           # Engine, session e get_db
│   ├── models/
│   │   └── indicator.py            # Model SQLAlchemy com Decimal
│   ├── schemas/
│   │   └── indicator.py            # Validação Pydantic
│   ├── repositories/
│   │   └── indicator_repository.py # Queries temporais complexas
│   ├── services/
│   │   ├── indicator_service.py    # Lógica de negócio
│   │   ├── data_fetcher.py         # Fetch automático da API BCB
│   │   └── scheduler.py            # APScheduler (diário 13:00 seg-sex)
│   ├── routers/
│   │   └── indicators.py           # Endpoints da API
│   ├── config.py                   # Settings via pydantic-settings
│   └── main.py                     # FastAPI app + lifecycle
├── static/
│   └── index.html                  # Frontend SPA (Dashboard, Consulta, Médias, Variação)
├── tests/
│   ├── conftest.py                 # Fixtures de teste (DB isolado)
│   └── test_api.py                 # 24 testes automatizados
├── seed.py                         # Dados iniciais
├── requirements.txt
└── .env
```

## Instalação

```bash
# Criar ambiente virtual (recomendado)
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# Instalar dependências
pip install -r requirements.txt
```

## Inicialização

```bash
# Iniciar servidor (porta 8000)
uvicorn app.main:app --reload

# Docs interativos
# http://localhost:8000/docs
```

### Sincronização de dados

A sincronização com a API do Banco Central ocorre automaticamente todos os dias úteis às 13:00. Também pode ser acionada manualmente:

```bash
curl -X POST http://localhost:8000/api/v1/indicators/sync
```

Status da última sincronização:
```bash
curl http://localhost:8000/api/v1/indicators/sync/status
```

## Endpoints

### Inserir cotação (upsert)

```bash
curl -X POST http://localhost:8000/api/v1/indicators/ \
  -H "Content-Type: application/json" \
  -d '{"indicator_type": "DOLAR", "reference_date": "2025-07-14", "value": 5.850000, "source": "BACEN"}'
```

### Inserção em lote (bulk)

```bash
curl -X POST http://localhost:8000/api/v1/indicators/bulk \
  -H "Content-Type: application/json" \
  -d '{"indicators": [
    {"indicator_type": "DOLAR", "reference_date": "2025-07-15", "value": 5.870000},
    {"indicator_type": "EURO", "reference_date": "2025-07-15", "value": 6.320000}
  ]}'
```

### Listar com filtros

```bash
# Todos de um tipo
curl "http://localhost:8000/api/v1/indicators/?indicator_type=DOLAR"

# Filtrar por período
curl "http://localhost:8000/api/v1/indicators/?indicator_type=DOLAR&start_date=2025-01-01&end_date=2025-06-30"
```

### Listar com paginação

```bash
curl "http://localhost:8000/api/v1/indicators/?indicator_type=DOLAR&page=1&per_page=50"
```

Resposta:
```json
{
  "items": [...],
  "total": 12914,
  "page": 1,
  "per_page": 50,
  "pages": 259
}
```

### Dados para gráfico (com downsampling)

Endpoint otimizado para gráficos — limita a 500 pontos no máximo, aplicando downsampling quando necessário.

```bash
curl "http://localhost:8000/api/v1/indicators/chart-data?indicator_type=DOLAR&max_points=300"
```

### Último registro

```bash
curl "http://localhost:8000/api/v1/indicators/latest/DOLAR"
```

### Média mensal

```bash
curl "http://localhost:8000/api/v1/indicators/monthly-average?indicator_type=DOLAR&year=2025&month=2"
```

### Médias anuais

```bash
curl "http://localhost:8000/api/v1/indicators/yearly-averages?indicator_type=DOLAR&year=2025"
```

### Variação percentual

```bash
curl "http://localhost:8000/api/v1/indicators/variation?indicator_type=DOLAR&start_date=2025-01-02&end_date=2025-03-07"
```

Resposta:
```json
{
  "indicator_type": "DOLAR",
  "start_date": "2025-01-02",
  "end_date": "2025-03-07",
  "start_value": "5.923400",
  "end_value": "5.845600",
  "absolute_variation": "-0.077800",
  "percentual_variation": "-1.3134"
}
```

### Variação automática

```bash
curl "http://localhost:8000/api/v1/indicators/variation/auto/DOLAR?target_date=2025-02-05"
```

### Remover registro

```bash
curl -X DELETE http://localhost:8000/api/v1/indicators/41
```

## Frontend

Dashboard completo com 4 abas:

- **Dashboard** — Cards com valores atuais, gráficos separados de Câmbio e Índices, seletores de período e toggle por indicador
- **Consulta** — Busca paginada com filtros, exportação CSV, exclusão de registros
- **Médias Mensais** — Gráfico de barras com média, mínimo e máximo por mês
- **Variação** — Cálculo de variação entre duas datas com busca por datas próximas

## Testes

```bash
python -m pytest tests/ -v
```

24 testes cobrindo: CRUD, paginação, chart-data, variação, médias, bulk insert, health check.

## Detalhes Técnicos

### Precisão financeira

`Numeric(18,6)` no banco e `Decimal` no Pydantic evitam erros de ponto flutuante.

### Dados históricos (desde 2002)

O fetcher baixa dados em blocos (2 anos para OLINDA, 9 anos para SGS) para respeitar limites da API BCB. Duplicatas entre blocos são eliminadas com deduplication por data.

### Upsert

POST verifica existência por tipo + data. Se existir, atualiza; senão, insere.

## Configuração

Variável de ambiente no `.env`:

```
DATABASE_URL=sqlite:///./indices_economicos.db
```

Para PostgreSQL:
```
DATABASE_URL=postgresql://user:password@localhost:5432/indices_economicos
```
