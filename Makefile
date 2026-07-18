# EuroBot monorepo task runner.
#
# Run `make` or `make help` for the target list.
#
# SHELL: this Makefile assumes a POSIX shell (WSL, Git Bash, macOS, Linux).
# On Windows, run it from WSL - not from cmd.exe or PowerShell, where GNU make
# would pick cmd.exe as the shell and none of these recipes would parse.
SHELL := /bin/sh

# Backend tooling runs inside the running api container, so no local Python 3.12
# venv is needed. Override with e.g. `make lint-api DC="docker-compose"`.
DC := docker compose

.DEFAULT_GOAL := help
.PHONY: help setup install install-web install-landing up down stop logs ps \
        dev-api dev-web dev-landing shell-api \
        lint lint-api lint-web lint-landing \
        lint-fix lint-fix-api lint-fix-web lint-fix-landing \
        format format-api format-web format-landing \
        format-check format-check-api format-check-web format-check-landing \
        test test-api test-web build build-web build-landing build-widget \
        clean clean-all

## ---------------------------------------------------------------- help ----

help: ## Show this help
	@awk 'BEGIN {FS = ":.*##"; print "EuroBot monorepo - available make targets\n"} \
		/^## -+ .+ -+$$/ { gsub(/^## -+ | -+$$/, ""); printf "\n  \033[1m%s\033[0m\n", toupper($$0); next } \
		/^[a-zA-Z0-9_-]+:.*##/ { printf "    \033[36m%-22s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)
	@printf '\n  Quickstart:\n'
	@printf '    make setup && make install    one-time: env files + npm deps\n'
	@printf '    make up                       backend on http://localhost:8000\n'
	@printf '    make dev-web                  frontend on http://localhost:3000\n'
	@printf '    make dev-landing              landing page on http://localhost:3001\n\n'

## --------------------------------------------------------------- setup ----

setup: ## Create env files from templates (never overwrites an existing file)
	@if [ -f api/.env ]; then echo "api/.env exists - left alone"; \
		else cp api/example.env api/.env && echo "created api/.env - fill in your secrets"; fi
	@if [ -f web/.env.local ]; then echo "web/.env.local exists - left alone"; \
		else cp web/.env.example web/.env.local && echo "created web/.env.local"; fi
	@if [ -f landing-page/.env.local ]; then echo "landing-page/.env.local exists - left alone"; \
		else cp landing-page/.env.example landing-page/.env.local && echo "created landing-page/.env.local - fill in Supabase keys"; fi

install: install-web install-landing ## Install npm deps for both frontends

install-web: ## Install npm deps for web/
	cd web && npm install

install-landing: ## Install npm deps for landing-page/
	cd landing-page && npm install

## ----------------------------------------------------------- run / dev ----

up: ## Start the backend stack in the background
	cd api && $(DC) up -d --build

dev-api: up ## Start the backend stack and follow its logs
	cd api && $(DC) logs -f api

dev-web: ## Run the main frontend dev server on http://localhost:3000
	cd web && npm run dev

dev-landing: ## Run the landing page dev server on http://localhost:3001
	cd landing-page && npm run dev

down: ## Stop the backend stack and remove its containers
	cd api && $(DC) down

stop: ## Stop the backend stack, keeping containers
	cd api && $(DC) stop

logs: ## Follow api container logs
	cd api && $(DC) logs -f api

ps: ## Show backend stack status
	cd api && $(DC) ps

shell-api: ## Open a shell inside the running api container
	cd api && $(DC) exec api /bin/bash

## ---------------------------------------------------------------- lint ----

lint: lint-api lint-web lint-landing ## Lint everything

lint-api: ## Ruff check (runs inside the api container)
	cd api && $(DC) exec -T api ruff check app tests

lint-web: ## ESLint on web/
	cd web && npm run lint

lint-landing: ## ESLint on landing-page/
	cd landing-page && npm run lint

lint-fix: lint-fix-api lint-fix-web lint-fix-landing ## Lint and autofix everything

lint-fix-api: ## Ruff check --fix (runs inside the api container)
	cd api && $(DC) exec -T api ruff check app tests --fix

lint-fix-web: ## ESLint --fix on web/
	cd web && npm run lint:fix

lint-fix-landing: ## ESLint --fix on landing-page/
	cd landing-page && npm run lint:fix

## -------------------------------------------------------------- format ----

format: format-api format-web format-landing ## Format everything

format-api: ## Ruff format (runs inside the api container)
	cd api && $(DC) exec -T api ruff format app tests

format-web: ## Prettier write on web/
	cd web && npm run format

format-landing: ## Prettier write on landing-page/
	cd landing-page && npm run format

format-check: format-check-api format-check-web format-check-landing ## Check formatting everywhere (no writes)

format-check-api: ## Ruff format --check (runs inside the api container)
	cd api && $(DC) exec -T api ruff format app tests --check

format-check-web: ## Prettier check on web/
	cd web && npm run format:check

format-check-landing: ## Prettier check on landing-page/
	cd landing-page && npm run format:check

## ---------------------------------------------------------------- test ----

test: test-api test-web ## Run all test suites

test-api: ## pytest (runs inside the api container - needs `make up` first)
	cd api && $(DC) exec -T api pytest --tb=short -v

test-web: ## No frontend tests exist yet - prints a notice instead of passing silently
	@echo "No frontend tests configured."
	@echo "  Neither web/ nor landing-page/ has a test runner installed"
	@echo "  (no jest, vitest, playwright or testing-library)."
	@echo "  This target is a placeholder so a green 'make test' does not"
	@echo "  imply the frontends are covered. Verify UI changes by running the app."

## --------------------------------------------------------------- build ----

build: build-web build-landing ## Production build of both frontends

build-web: ## next build for web/
	cd web && npm run build

build-landing: ## next build for landing-page/
	cd landing-page && npm run build

build-widget: ## Rebuild the embeddable widget into web/public/widget.js
	cd web && npm run build:widget

## --------------------------------------------------------------- clean ----

clean: ## Remove build artifacts and caches (keeps node_modules)
	rm -rf web/.next landing-page/.next api/.pytest_cache api/.ruff_cache
	find . -name tsconfig.tsbuildinfo -not -path './*/node_modules/*' -delete
	find api -name __pycache__ -type d -prune -exec rm -rf {} +
	@echo "cleaned build artifacts and caches"

clean-all: clean ## Also remove node_modules and the backend stack with its volumes
	cd api && $(DC) down -v
	rm -rf web/node_modules landing-page/node_modules node_modules
	@echo "removed node_modules - run: make install"
