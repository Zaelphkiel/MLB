# MLB Analysis — Ultra Project

Complete MLB match analysis system: stats, lineups, injuries, weather, predictions from **50+ sources**.

## Architecture

```
mlb-analysis/
├── src/
│   ├── collectors/
│   │   ├── mlb_official/      # MLB Stats API (schedule, lineups, injuries, transactions, pitchers)
│   │   ├── advanced_stats/    # FanGraphs, Baseball Savant, Baseball-Reference, RosterResource
│   │   ├── lineups_news/      # RotoWire, RotoGrinders, Rotoworld, CBS Sports
│   │   ├── weather/           # RotoGrinders Weather, BallparkPal, Weather.gov
│   │   └── predictions/       # TeamRankings, Dimers, Covers, Pickswise
│   ├── analysis/
│   │   ├── pitcher_analyzer.py    # ERA vs FIP/xFIP/SIERA, K%, velocity trend
│   │   ├── batter_analyzer.py     # wRC+, xwOBA, platoon splits
│   │   ├── bullpen_analyzer.py    # Workload, closer availability, fatigue
│   │   ├── weather_analyzer.py    # Wind, temperature, rain delay risk, dome
│   │   ├── matchup_analyzer.py    # Full matchup aggregation + win probability
│   │   └── report_generator.py   # Rich text + JSON reports
│   ├── storage/
│   │   ├── models/                # SQLAlchemy 2.0 models (teams, players, games, stats...)
│   │   └── migrations/            # Alembic migrations
│   ├── scheduler/
│   │   ├── celery_app.py          # Celery + Redbeat scheduler
│   │   └── tasks.py               # All collection/analysis tasks
│   └── api/
│       ├── main.py                # FastAPI app
│       └── routers/               # /games /teams /players /analysis
├── config/settings.py
├── docker-compose.yml
└── Dockerfile
```

## Data Sources (from guide document)

| Priority | Category | Sources |
|---|---|---|
| 1 | Official MLB | MLB.com, Probable Pitchers, Starting Lineups, Injury Report, Transactions |
| 2 | Advanced Stats | FanGraphs, Baseball Savant (Statcast), Baseball-Reference, RosterResource |
| 3 | Lineups/News | RotoWire, RotoGrinders, Rotoworld/NBC, CBS Sports, ESPN, RotoBaller, MLB Trade Rumors |
| 4 | Weather | RotoGrinders Weather, Covers Weather, BallparkPal, Weather.gov |
| 5 | Predictions | TeamRankings, Dimers, Stats Insider, Covers, Pickswise, Action Network |

## Quick Start

```bash
# 1. Copy env
cp .env.example .env

# 2. Start services
docker-compose up -d db redis

# 3. Install deps
pip install -e ".[dev]"

# 4. Run migrations
alembic upgrade head

# 5. Start API
uvicorn src.api.main:app --reload

# 6. Start worker
celery -A src.scheduler.celery_app worker --loglevel=info

# 7. Start scheduler
celery -A src.scheduler.celery_app beat --scheduler redbeat.RedBeatScheduler
```

## CLI Usage

```bash
# Today's schedule
mlb schedule

# Analyze a specific game
mlb analyze 748123

# Weather for all stadiums
mlb weather

# Latest player news
mlb news --limit 30

# Full daily analysis
mlb daily --text
```

## API Endpoints

```
GET /games/schedule?game_date=2025-05-07
GET /games/{game_pk}
GET /games/{game_pk}/lineups
GET /games/probable-pitchers

GET /teams/injuries
GET /teams/{team_id}/injuries
GET /teams/{team_abbr}/depth-chart
GET /teams/stats/batting
GET /teams/stats/pitching

GET /players/news
GET /players/news/injuries
GET /players/{player_id}/stats
GET /players/{player_id}/statcast
GET /players/{player_id}/pitch-arsenal
GET /players/leaderboard/batting
GET /players/leaderboard/statcast-batting

GET /analysis/matchup/{game_pk}
GET /analysis/matchup/{game_pk}/report
GET /analysis/daily
GET /analysis/weather/today
GET /analysis/predictions/today
GET /analysis/checklist/{game_pk}
```

## Pre-Game Checklist (from source document)

1. Starter confirmed? No bullpen game/opener/scratch?
2. Lineup confirmed? Rest days, call-ups, platoon?
3. Injuries checked (2-3 sources)?
4. Weather: wind, rain, temperature, roof status?
5. Bullpen availability (last 3 days workload)?
6. Pitcher quality: FIP/xFIP/xERA, K-BB%, velocity?
7. Batting splits vs today's pitcher hand (last 14/30 days)?
8. Park factor + weather effect on total/HR?
9. 3+ models/predictions compared after lineup/weather update?
10. Fresh news in last 30-60 min?
