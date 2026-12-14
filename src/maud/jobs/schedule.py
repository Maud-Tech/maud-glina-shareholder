"""O QUE roda QUANDO. O código de cada job mora no módulo dono, exposto pelo jobs.py dele."""

from datetime import timedelta

from maud.integration import jobs as integration_jobs
from maud.jobs.scheduler import Job
from maud.modules.operations import jobs as operation_jobs

JOBS: list[Job] = [
    Job(
        "operations.expire_buy_reservations",
        timedelta(minutes=1),
        operation_jobs.expire_buy_reservations,
    ),
    Job("integration.dispatch_outbox", timedelta(seconds=10), integration_jobs.dispatch_outbox),
    Job(
        "integration.dispatch_management_capital_movements",
        timedelta(seconds=10),
        integration_jobs.dispatch_management_capital_movements,
    ),
]
