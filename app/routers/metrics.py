"""Numbers for Prometheus about the background work, read when it asks."""

from collections.abc import Iterator

from prometheus_client.core import GaugeMetricFamily, Metric
from prometheus_client.registry import Collector
from redis import Redis

from app.core.config import get_settings
from app.databases.postgres import session_scope
from app.modules.books.dependencies import get_outbox_service
from app.modules.jobs.services import JobService
from app.providers.llm import usage_today


class WorkCollector(Collector):
    def describe(self) -> list[Metric]:
        return []

    def collect(self) -> Iterator[Metric]:
        with session_scope() as session:
            jobs, events = JobService(session).count_by_status(), get_outbox_service(session).count_by_status()
        yield self._by_status("booksum_jobs", "Background jobs", jobs)
        yield self._by_status("booksum_outbox_events", "Search-index updates", events)
        queue = Redis.from_url(get_settings().broker_url, socket_timeout=5, socket_connect_timeout=5)
        yield GaugeMetricFamily("booksum_queue_length", "Messages waiting for a worker", float(queue.llen("celery")))
        for name, value in usage_today().items():
            yield GaugeMetricFamily(f"booksum_llm_{name}_today", f"Model {name} since midnight UTC", float(value))

    def _by_status(self, name: str, about: str, counts: dict[str, int]) -> Metric:
        metric = GaugeMetricFamily(name, about, labels=["status"])
        for status, count in counts.items():
            metric.add_metric([status], count)
        return metric
