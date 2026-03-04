from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# Persistent scheduler storage so jobs survive bot restarts.
scheduler = AsyncIOScheduler(
    jobstores={"default": SQLAlchemyJobStore(url="sqlite:///scheduler_jobs.sqlite")},
    job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 3600},
)
