.PHONY: up down logs test smoke
up:
	docker compose up -d --build
down:
	docker compose down
logs:
	docker compose logs -f --tail=100
test:
	python -m pytest -q
smoke:
	bash scripts/smoke.sh
