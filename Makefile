.PHONY: install run scrape setup docker-build docker-run docker-stop clean test

install:
	pip install -r requirements.txt
	playwright install

setup:
	python scripts/init_db.py

run:
	python main.py

linkedin-cookies:
	python src/scrapers/linkedin_login.py

test:
	python -m pytest tests/ -v

docker-build:
	docker compose build

docker-run:
	docker compose up -d

docker-run-scheduler:
	docker compose up -d scheduler

docker-stop:
	docker compose down

docker-logs:
	docker compose logs -f app

docker-clean:
	docker compose down -v
	docker system prune -f

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name .pytest_cache -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf output/*.json output/*.csv output/*.txt
	rm -rf data/*.db data/*.sqlite
