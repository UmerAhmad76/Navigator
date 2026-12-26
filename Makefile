.PHONY: setup test benchmark train logs down up backup restore observe e2e load migrate tracking
setup:
	bash setup.sh
test:
	docker compose run --rm --no-deps -e MODEL=/tmp/check.joblib -e COVERAGE_FILE=/tmp/.coverage api sh -ec 'python -m agent.train >/tmp/report && python -m pytest -p no:cacheprovider --cov=agent --cov-config=.coveragerc --cov-fail-under=90 --cov-report=term-missing'
benchmark:
	docker compose run --rm --no-deps worker python -m agent.benchmark
train:
	docker compose build api
	docker compose run --rm --no-deps -e MODEL=/tmp/replay.joblib worker python -m agent.train
tracking:
	docker compose --profile ml run --rm --build trainer
logs:
	docker compose logs -f --tail 80
down:
	docker compose down
up:
	docker compose up -d --wait
backup:
	bash ops/backup.sh
restore:
	bash ops/restore.sh "$(FILE)"
migrate:
	docker compose run --rm --no-deps api python -m alembic upgrade head
observe:
	OTEL_EXPORTER_OTLP_ENDPOINT=http://traces:4318 docker compose --profile observe up -d
e2e:
	docker compose run --rm --no-deps -e APP_URL=http://api:8000 api python tests/e2e.py
load:
	docker compose run --rm --no-deps api python tests/load.py

package:
	python3 ops/package.py
