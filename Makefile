COMPOSE ?= docker compose

.PHONY: help up seed seed_data migrate down clean restart build logs ps shell psql
.DEFAULT_GOAL := help

help: ## Список команд
	@grep -E '^[a-z_]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

# --wait ждёт healthcheck backend; seed_data явным шагом, а не в command контейнера
up: ## Собрать, запустить и заполнить базу (справочники и мок-данные)
	$(COMPOSE) up -d --build --wait
	@$(MAKE) --no-print-directory seed_data
	@echo
	@echo "frontend  http://localhost:5173"
	@echo "backend   http://localhost:8000/docs"
	@echo "demo      demo@example.com / demo.paid@example.com, пароль DemoPass123"

seed: ## Справочники: темы, курсы, уроки, задания
	$(COMPOSE) exec backend python -m app.seed

seed_data: ## Справочники + мок-данные (make seed_data args="--reset --users 200")
	$(COMPOSE) exec backend python -m app.seed --demo $(args)

migrate: ## Применить миграции
	$(COMPOSE) exec backend alembic upgrade head

down: ## Остановить контейнеры
	$(COMPOSE) down

clean: ## Остановить и удалить базу (volume)
	$(COMPOSE) down -v

restart: down up ## Перезапустить проект

build: ## Пересобрать образы
	$(COMPOSE) build

logs: ## Логи (make logs s=backend - один сервис)
	$(COMPOSE) logs -f $(s)

ps: ## Статус контейнеров
	$(COMPOSE) ps

shell: ## Shell в контейнере backend
	$(COMPOSE) exec backend sh

psql: ## psql в контейнере db
	$(COMPOSE) exec db psql -U shag shag
