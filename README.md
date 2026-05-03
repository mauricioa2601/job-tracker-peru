# Job Tracker Peru

Sistema automatizado de rastreo de oportunidades laborales en tecnologia y datos para 40 empresas lideres de Peru (mineria, energia, industria, hidrocarburos, transporte).

## Stack

| Capa | Tecnologia |
|------|-----------|
| **Python** | 3.12 |
| **BD** | SQLite (dev) / PostgreSQL (prod) |
| **Scraping** | Playwright + BeautifulSoup + stealth |
| **Deduplicacion** | thefuzz + python-Levenshtein |
| **Deploy** | Docker / AWS / GCP |

## Como funciona

```
[Scraping] --> [Filtro Tech] --> [Deduplicacion] --> [Categorizacion] --> [Export]
   |               |                  |                    |                   |
Careers         Keywords           Fuzzy               DE/BI/DS           JSON/CSV
LinkedIn        scoring            matching             categorias         Summary
Portales                                               por relevancia     SQLite
```

## Instalacion

```bash
# 1. Clonar
git clone https://github.com/mauricioa2601/job-tracker-peru.git
cd job-tracker-peru

# 2. Instalar
make install
make setup

# 3. Ejecutar
make run
```

## Uso

```bash
# Pipeline completo
make run

# Guardar cookies de LinkedIn (una vez)
make linkedin-cookies

# Docker
make docker-build
make docker-run

# Scheduling (lunes 9am)
docker compose up -d scheduler
```

## Estructura

```
├── main.py                     # Pipeline principal
├── config/
│   ├── companies.yaml          # 40 empresas
│   └── settings.py             # Configuracion
├── src/
│   ├── db/models.py            # Modelos SQLAlchemy
│   ├── scrapers/               # Playwright scrapers
│   │   ├── careers_scraper.py  # Paginas oficiales (Workday, SAP, custom)
│   │   ├── linkedin_scraper.py # LinkedIn con cookies auth
│   │   └── portal_scraper.py   # Bumeran, Computrabajo, Indeed
│   ├── processors/
│   │   ├── job_processor.py    # Filtro + dedup + categorizacion
│   │   └── job_exporter.py     # JSON, CSV, summary
│   └── utils/
│       └── company_loader.py   # Carga de empresas
├── scripts/
│   ├── init_db.py              # Inicializar BD
│   ├── scheduler.py            # Scheduling semanal
│   └── linkedin_login.py       # Login manual LinkedIn
├── Dockerfile
├── docker-compose.yml
└── docs/deploy.md              # Guia de deploy
```

## Empresas con Careers Pages Verificadas

| Empresa | URL | ATS |
|---------|-----|-----|
| Repsol | `repsol.wd3.myworkdayjobs.com/repsol` | Workday |
| Minsur | `minsurl.com/trabaja-con-nosotros` | Custom |
| Yura | `yura.com.pe/trabaja-con-nosotros` | Custom |
| Primax | `primax.com.pe/trabaja-con-nosotros` | Custom |
| Akzo Nobel | `akzonobel.com/en/careers` | Custom |

## Resultados de Prueba

- **39 jobs** extraidos de 5 carreras pages
- Filtro de keywords: descarta roles no-tech automaticamente
- Scoring de relevancia: prioriza roles con mas keywords tech
- Deduplicacion fuzzy: unifica ofertas similares priorizando fuente oficial
- Export a JSON, CSV y summary

## Deploy

Ver [docs/deploy.md](docs/deploy.md) para guias de deploy a:
- AWS EC2 (~$32/mes)
- AWS ECS Fargate (~$0.64/mes)
- GCP Cloud Run (~$0.04/mes)
- Railway (~$5/mes)
