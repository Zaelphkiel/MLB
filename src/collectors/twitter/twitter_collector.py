"""
X.com (Twitter) collector — searches for MLB news, lineups, injuries.

Uses the user's ALREADY LOGGED-IN Chrome browser via CDP.
No API key needed. All searches run in the real browser session.

Key searches:
  - Probable pitchers / confirmed starters
  - Injuries / scratches / IL moves
  - Late-breaking lineup news
  - Beat writers for each team
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import structlog
from playwright.async_api import Page

from config import settings
from src.browser.chrome_manager import get_chrome_manager

log = structlog.get_logger()

TWITTER_BASE = "https://x.com"
TWITTER_SEARCH = "https://x.com/search"

# MLB beat writers and news accounts to prioritize
PRIORITY_ACCOUNTS = [
    "mlbtraderumors", "rotowire", "Ken_Rosenthal", "JonHeyman", "Feinsand",
    "Buster_ESPN", "MattWiner", "CespedesFamily", "hoodietommy",
    "RosterResource", "FanGraphs", "BaseballSavant",
    # Team beat writers
    "BNightengale", "ZachrymerMLB", "TroyPaterson", "SamBlum3",
    "ChrisCareyWSOX", "BryanHoch", "lindseyadler",
]

# Search query templates
SEARCH_QUERIES = {
    "lineups_today": '("lineup" OR "starting lineup" OR "batting order") MLB filter:news -filter:retweets',
    "injuries": '("injury" OR "IL" OR "injured list" OR "scratch" OR "day-to-day" OR "DTD") MLB -filter:retweets',
    "probable_pitchers": '("probable pitcher" OR "starting pitcher" OR "takes the mound") MLB -filter:retweets',
    "roster_moves": '("recalled" OR "optioned" OR "designated" OR "activated" OR "placed on") MLB -filter:retweets',
    "late_news": 'MLB baseball "tonight" OR "today" -filter:retweets',
}

# Team name → search terms
TEAM_SEARCH_MAP = {
    "New York Yankees": "Yankees",
    "Boston Red Sox": "RedSox",
    "Los Angeles Dodgers": "Dodgers",
    "Houston Astros": "Astros",
    "Atlanta Braves": "Braves",
    "Chicago Cubs": "Cubs",
    "San Francisco Giants": "SFGiants",
    "New York Mets": "Mets",
    "Philadelphia Phillies": "Phillies",
    "Toronto Blue Jays": "BlueJays",
    "Minnesota Twins": "Twins",
    "Tampa Bay Rays": "RaysBaseball",
    "Seattle Mariners": "Mariners",
    "San Diego Padres": "Padres",
    "Cleveland Guardians": "CleGuardians",
    "Baltimore Orioles": "Orioles",
    "Arizona Diamondbacks": "Dbacks",
    "Texas Rangers": "Rangers",
    "Chicago White Sox": "WhiteSox",
    "Colorado Rockies": "Rockies",
    "Cincinnati Reds": "Reds",
    "Pittsburgh Pirates": "Pirates",
    "Milwaukee Brewers": "Brewers",
    "Kansas City Royals": "Royals",
    "Detroit Tigers": "Tigers",
    "Los Angeles Angels": "Angels",
    "Oakland Athletics": "Athletics",
    "Miami Marlins": "Marlins",
    "Washington Nationals": "Nationals",
    "St. Louis Cardinals": "Cardinals",
}


@dataclass
class Tweet:
    tweet_id: str
    author: str
    author_handle: str
    text: str
    timestamp: str
    likes: int = 0
    retweets: int = 0
    url: str = ""
    is_priority_source: bool = False
    tags: list[str] = field(default_factory=list)  # injury / lineup / pitcher / roster


class TwitterCollector:
    source_name = "twitter"

    async def collect(self, teams: list[str] | None = None) -> list[Tweet]:
        """Main collection: all MLB news types."""
        all_tweets: list[Tweet] = []
        queries = list(SEARCH_QUERIES.values())

        # Add team-specific queries if teams are specified
        if teams:
            for team in teams[:4]:  # limit to avoid too many requests
                term = TEAM_SEARCH_MAP.get(team, team.split()[-1])
                queries.append(f'{term} (lineup OR injury OR pitcher) -filter:retweets')

        manager = await get_chrome_manager()
        page = await manager.new_page()
        try:
            for query in queries:
                try:
                    tweets = await self._search(page, query)
                    all_tweets.extend(tweets)
                    await asyncio.sleep(2)
                except Exception as e:
                    log.warning("twitter_search_failed", query=query[:50], error=str(e))
        finally:
            await page.close()

        # Deduplicate by tweet_id
        seen: set[str] = set()
        unique: list[Tweet] = []
        for t in all_tweets:
            if t.tweet_id not in seen:
                seen.add(t.tweet_id)
                unique.append(t)

        # Sort: priority sources first, then by timestamp
        unique.sort(key=lambda t: (not t.is_priority_source, t.timestamp), reverse=False)
        log.info("twitter_collected", total=len(unique))
        return unique

    async def search_team_news(self, team_name: str) -> list[Tweet]:
        """Search for news about a specific team."""
        term = TEAM_SEARCH_MAP.get(team_name, team_name.split()[-1])
        queries = [
            f'{term} lineup today',
            f'{term} injury OR IL OR scratch',
            f'{term} pitcher tonight',
        ]
        all_tweets: list[Tweet] = []
        manager = await get_chrome_manager()
        page = await manager.new_page()
        try:
            for q in queries:
                tweets = await self._search(page, q)
                all_tweets.extend(tweets)
                await asyncio.sleep(1.5)
        finally:
            await page.close()
        return all_tweets

    async def search_player_news(self, player_name: str) -> list[Tweet]:
        """Search for news about a specific player."""
        query = f'"{player_name}" (injury OR lineup OR IL OR scratch OR roster) -filter:retweets'
        manager = await get_chrome_manager()
        page = await manager.new_page()
        try:
            return await self._search(page, query)
        finally:
            await page.close()

    async def get_beat_writer_feed(self, handle: str, limit: int = 20) -> list[Tweet]:
        """Get latest tweets from a specific account (beat writer)."""
        url = f"{TWITTER_BASE}/{handle}"
        manager = await get_chrome_manager()
        page = await manager.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(2000)
            return await self._extract_tweets(page, limit=limit, handle_filter=handle)
        finally:
            await page.close()

    async def get_all_beat_writers(self, limit_per_writer: int = 10) -> list[Tweet]:
        """Fetch latest from all priority MLB accounts."""
        all_tweets: list[Tweet] = []
        for handle in PRIORITY_ACCOUNTS[:8]:  # limit requests
            try:
                tweets = await self.get_beat_writer_feed(handle, limit_per_writer)
                all_tweets.extend(tweets)
                await asyncio.sleep(2)
            except Exception as e:
                log.warning("twitter_beat_writer_failed", handle=handle, error=str(e))
        return all_tweets

    # ── Internal methods ──────────────────────────────────────────────────

    async def _search(self, page: Page, query: str, limit: int = 20) -> list[Tweet]:
        """Execute a search on X.com and extract tweets."""
        search_url = f"{TWITTER_SEARCH}?q={query}&src=typed_query&f=live"
        log.debug("twitter_search", query=query[:60])

        await page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(2500)

        # Wait for tweet content to load
        try:
            await page.wait_for_selector("[data-testid='tweet']", timeout=8000)
        except Exception:
            log.debug("twitter_no_tweets", query=query[:40])
            return []

        # Scroll to load more tweets
        for _ in range(2):
            await page.evaluate("window.scrollBy(0, 800)")
            await page.wait_for_timeout(1000)

        tweets = await self._extract_tweets(page, limit=limit)
        self._tag_tweets(tweets)
        return tweets

    async def _extract_tweets(
        self, page: Page, limit: int = 20, handle_filter: str | None = None
    ) -> list[Tweet]:
        tweets: list[Tweet] = []
        try:
            tweet_data = await page.evaluate(f"""
                () => {{
                    const tweets = [];
                    const articles = document.querySelectorAll('article[data-testid="tweet"]');
                    articles.forEach((article, i) => {{
                        if (i >= {limit}) return;
                        try {{
                            const handle = (article.querySelector('[data-testid="User-Name"] a') || {{}}).href || '';
                            const authorHandle = handle.split('/').pop() || '';
                            const authorName = (article.querySelector('[data-testid="User-Name"] span') || {{}}).innerText || '';
                            const text = (article.querySelector('[data-testid="tweetText"]') || {{}}).innerText || '';
                            const time = (article.querySelector('time') || {{}}).dateTime || '';
                            const tweetLink = (article.querySelector('a[href*="/status/"]') || {{}}).href || '';
                            const tweetId = tweetLink.split('/status/')[1]?.split('?')[0] || '';

                            // Engagement counts
                            const likeEl = article.querySelector('[data-testid="like"] span');
                            const rtEl = article.querySelector('[data-testid="retweet"] span');
                            const likes = parseInt((likeEl || {{}}).innerText?.replace(/[^0-9]/g,'') || '0') || 0;
                            const rts = parseInt((rtEl || {{}}).innerText?.replace(/[^0-9]/g,'') || '0') || 0;

                            if (text && tweetId) {{
                                tweets.push({{
                                    tweet_id: tweetId,
                                    author: authorName,
                                    author_handle: authorHandle,
                                    text: text,
                                    timestamp: time,
                                    likes: likes,
                                    retweets: rts,
                                    url: tweetLink,
                                }});
                            }}
                        }} catch(e) {{}}
                    }});
                    return tweets;
                }}
            """)

            for td in (tweet_data or []):
                if handle_filter and td.get("author_handle", "").lower() != handle_filter.lower():
                    continue
                tweet = Tweet(
                    tweet_id=td.get("tweet_id", ""),
                    author=td.get("author", ""),
                    author_handle=td.get("author_handle", ""),
                    text=td.get("text", ""),
                    timestamp=td.get("timestamp", ""),
                    likes=td.get("likes", 0),
                    retweets=td.get("retweets", 0),
                    url=td.get("url", ""),
                    is_priority_source=td.get("author_handle", "").lower() in {
                        a.lower() for a in PRIORITY_ACCOUNTS
                    },
                )
                tweets.append(tweet)
        except Exception as e:
            log.warning("twitter_extract_failed", error=str(e))
        return tweets

    def _tag_tweets(self, tweets: list[Tweet]) -> None:
        INJURY_KW = {"injury", "injured", "il", "day-to-day", "dtd", "scratch", "out", "dl"}
        LINEUP_KW = {"lineup", "batting order", "starting", "confirmed", "card"}
        PITCHER_KW = {"pitcher", "starts", "pitching", "mound", "era", "starter"}
        ROSTER_KW = {"recalled", "optioned", "dfa", "designated", "activated", "placed"}

        for tweet in tweets:
            text_lower = tweet.text.lower()
            if any(kw in text_lower for kw in INJURY_KW):
                tweet.tags.append("injury")
            if any(kw in text_lower for kw in LINEUP_KW):
                tweet.tags.append("lineup")
            if any(kw in text_lower for kw in PITCHER_KW):
                tweet.tags.append("pitcher")
            if any(kw in text_lower for kw in ROSTER_KW):
                tweet.tags.append("roster")

    def to_dict_list(self, tweets: list[Tweet]) -> list[dict]:
        return [
            {
                "tweet_id": t.tweet_id,
                "author": t.author,
                "handle": t.author_handle,
                "text": t.text,
                "timestamp": t.timestamp,
                "likes": t.likes,
                "retweets": t.retweets,
                "url": t.url,
                "priority_source": t.is_priority_source,
                "tags": t.tags,
            }
            for t in tweets
        ]
