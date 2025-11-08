# app/workers/worker.py
import os
from rq import Connection, Worker
from redis import Redis

# Ensure tasks are importable so RQ can find them
import app.workers.tasks  # noqa: F401

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
QUEUES = os.getenv("RQ_QUEUES", "dealbridge").split(",")


def main():
    redis = Redis.from_url(REDIS_URL)
    with Connection(redis):
        worker = Worker(QUEUES)
        worker.work(with_scheduler=True)


if __name__ == "__main__":
    main()
