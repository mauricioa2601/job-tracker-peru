# Job Tracker Perú 🇵🇪

Sistema automatizado de rastreo de oportunidades laborales en tecnología y datos para 40 empresas líderes de Perú.

## Stack Tecnológico

| Capa | Tecnología |
|------|-----------|
| **Python** | 3.12 |
| **BD** | SQLite (dev) → PostgreSQL (prod) |
| **Scraping** | Playwright + BeautifulSoup + stealth |
| **Deduplicación** | thefuzz + python-Levenshtein |
| **Deploy** | Docker → AWS/GCP |

## Estrategia de Scraping (sin servicios pagos)

1. **Páginas Oficiales** (Prioridad 1) - Playwright scrapea directamente cada careers page
2. **LinkedIn** (Prioridad 2) - Requiere login manual una vez (cookies)
3. **Portales** (Prioridad 3) - Bumeran, Computrabajo, Indeed

## Instalación

```bash
# 1. Crear entorno virtual
python3.12 -m venv venv
source venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Instalar navegadores Playwright
playwright install

# 4. Configurar variables
cp .env.example .env

# 5. Inicializar base de datos
python scripts/init_db.py
```

## Uso

```bash
# Ejecutar pipeline completo
python main.py

# Guardar cookies de LinkedIn (una sola vez)
python src/scrapers/linkedin_login.py

# Verificar empresas
python scripts/analyze_companies.py
```

## Estructura

```
├── config/             # Configuraciones y empresas
├── src/
│   ├── db/             # Modelos SQLAlchemy
│   ├── scrapers/       # Playwright scrapers
│   ├── processors/     # Filtrado + deduplicación
│   └── utils/          # Utilidades (email, etc.)
├── scripts/            # Scripts de inicialización
├── output/             # Resultados JSON
├── data/               # Base de datos SQLite
├── main.py             # Pipeline principal
├── Dockerfile
└── docker-compose.yml
```

## Empresas con Careers Pages Verificadas

| Empresa | URL | ATS |
|---------|-----|-----|
| Repsol | `repsol.wd3.myworkdayjobs.com/repsol` | Workday |
| Minsur | `minsurl.com/trabaja-con-nosotros` | Custom |
| Yura | `yura.com.pe/trabaja-con-nosotros` | Custom |
| Primax | `primax.com.pe/trabaja-con-nosotros` | Custom |
| Akzo Nobel | `akzonobel.com/en/careers` | Custom |

## Resultados de Prueba (Fase 2)

- **39 jobs** encontrados de carreras pages
- Filtro de keywords: descarta roles no-tech automáticamente
- Deduplicación fuzzy: unifica ofertas similares

## LinkedIn

LinkedIn requiere autenticación. Para habilitarlo:

1. Ejecuta `python src/scrapers/linkedin_login.py`
2. Inicia sesión en el navegador que se abre
3. Presiona ENTER para guardar cookies
4. Ejecuta `python main.py` normalmente
