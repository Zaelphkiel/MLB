"""Celery application factory with redbeat scheduler."""
from celery import Celery
from celery.schedules import crontab
from config import settings

app = Celery("mlb_analysis")

app.conf.update(
    broker_url=settings.celery_broker_url,
    result_backend=settings.celery_result_backend,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="America/New_York",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # Redbeat scheduler
    beat_scheduler="redbeat.RedBeatScheduler",
    redbeat_redis_url=settings.redis_url,
    beat_schedule={
        # ---- Morning routine (9 AM ET) ----
        "fetch-schedule-daily": {
            "task": "src.scheduler.tasks.fetch_schedule",
            "schedule": crontab(hour=9, minute=0),
        },
        "fetch-probable-pitchers-morning": {
            "task": "src.scheduler.tasks.fetch_probable_pitchers",
            "schedule": crontab(hour=9, minute=10),
        },
        "fetch-injuries-morning": {
            "task": "src.scheduler.tasks.fetch_injuries",
            "schedule": crontab(hour=9, minute=15),
        },
        "fetch-transactions-morning": {
            "task": "src.scheduler.tasks.fetch_transactions",
            "schedule": crontab(hour=9, minute=20),
        },
        # ---- Advanced stats (10 AM ET, once per day is enough) ----
        "fetch-fangraphs-stats": {
            "task": "src.scheduler.tasks.fetch_fangraphs_stats",
            "schedule": crontab(hour=10, minute=0),
        },
        "fetch-savant-stats": {
            "task": "src.scheduler.tasks.fetch_savant_stats",
            "schedule": crontab(hour=10, minute=30),
        },
        # ---- Lineup updates (every 30 min from 11 AM to 8 PM ET) ----
        "fetch-lineups-rotowire": {
            "task": "src.scheduler.tasks.fetch_rotowire_lineups",
            "schedule": crontab(minute="*/30", hour="11-20"),
        },
        "fetch-lineups-rotogrinders": {
            "task": "src.scheduler.tasks.fetch_rotogrinders_lineups",
            "schedule": crontab(minute="15,45", hour="11-20"),
        },
        # ---- News (every 15 min, all day) ----
        "fetch-player-news": {
            "task": "src.scheduler.tasks.fetch_player_news",
            "schedule": crontab(minute="*/15"),
        },
        # ---- Weather (every 30 min from 10 AM) ----
        "fetch-weather": {
            "task": "src.scheduler.tasks.fetch_weather",
            "schedule": crontab(minute="0,30", hour="10-23"),
        },
        # ---- Predictions (every 2 hours) ----
        "fetch-predictions": {
            "task": "src.scheduler.tasks.fetch_predictions",
            "schedule": crontab(minute=0, hour="*/2"),
        },
        # ---- Pre-game analysis (2 hours before first pitch, run at noon and 4 PM) ----
        "run-pre-game-analysis": {
            "task": "src.scheduler.tasks.run_pre_game_analysis",
            "schedule": crontab(hour="12,16,19", minute=0),
        },
        # ---- BetBoom: refresh odds every 20 min during live betting hours ----
        "fetch-betboom-odds": {
            "task": "src.scheduler.tasks.fetch_betboom_odds",
            "schedule": crontab(minute="*/20", hour="11-23"),
        },
        # ---- Twitter/X.com: MLB news every 10 min ----
        "fetch-twitter-news": {
            "task": "src.scheduler.tasks.fetch_twitter_news",
            "schedule": crontab(minute="*/10"),
        },
        # ---- Full betting card: generate at 11 AM, 2 PM, 5 PM ET ----
        "run-betting-pipeline": {
            "task": "src.scheduler.tasks.run_betting_pipeline",
            "schedule": crontab(hour="11,14,17", minute=30),
        },
    },
)

app.autodiscover_tasks(["src.scheduler"])
