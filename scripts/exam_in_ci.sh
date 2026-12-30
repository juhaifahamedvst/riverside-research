#!/usr/bin/env bash
# One part of the exam for a finished box: a database, a line and a model around it, then questions.
#   IMAGE=... bash scripts/exam_in_ci.sh 1/4        or: ... exam_in_ci.sh attacks
set -euo pipefail
: "${IMAGE:?which box?}"

docker network create exam
docker run -d --name db --network exam --shm-size 1g -e POSTGRES_PASSWORD=ci -e POSTGRES_DB=research \
  pgvector/pgvector:1.0.0-pg19-trixie
docker run -d --name redis --network exam redis:8.12.2
docker run -d --name model --network exam ollama/ollama:0.40.26
until docker exec db pg_isready -h 127.0.0.1 -U postgres && docker exec model ollama list; do sleep 1; done
docker exec model ollama pull qwen3:4b-instruct > /dev/null 2>&1

mkdir -p exam-result && chmod 777 exam-result
in_the_box() {
  docker run --rm --network exam -v "$PWD/exam:/app/exam:ro" -v "$PWD/exam-result:/app/traces" \
    -e DB_HOST=db -e DB_PORT=5432 -e REDIS_URL=redis://redis:6379/0 -e MODEL_HOST=http://model:11434 \
    -e OWNER_PASSWORD=ci -e DOOR_PASSWORD=ci-door -e HELPER_PASSWORD=ci-helper -e NIGHT_PASSWORD=ci-night \
    "$IMAGE" python -m "$@"
}
in_the_box research.migrate 2
in_the_box exam.small_library
in_the_box research.migrate
if [ "$1" = attacks ]; then
  in_the_box exam.find practice
  in_the_box exam.attacks
else
  in_the_box exam.run practice "$1"
fi
