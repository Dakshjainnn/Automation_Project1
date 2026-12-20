import os
import praw
from typing import List, Dict

def get_readonly_client() -> praw.Reddit:
    return praw.Reddit(
        client_id=os.getenv("REDDIT_CLIENT_ID"),
        client_secret=os.getenv("REDDIT_CLIENT_SECRET"),
        user_agent=os.getenv("REDDIT_USER_AGENT", "rd_clone/1.0"),
    )

def fetch_posts_real(subreddits: List[str], keywords: List[str], limit: int = 10) -> List[Dict]:
    """
    Fetch recent posts from multiple subreddits.
    If keywords provided, uses subreddit.search; else uses subreddit.new.
    Returns list of dicts compatible with your /discover pipeline.
    """
    reddit = get_readonly_client()
    results: List[Dict] = []

    for sub in [s.strip() for s in subreddits if s.strip()]:
        sr = reddit.subreddit(sub)

        if keywords:
            query = " OR ".join([k.strip() for k in keywords if k.strip()])
            posts = sr.search(query=query, sort="new", limit=limit)
        else:
            posts = sr.new(limit=limit)

        for p in posts:
            results.append({
                "title": p.title,
                "content": p.selftext or "",
                "subreddit": str(p.subreddit),
                "author": str(p.author) if p.author else "unknown",
                "permalink": "https://www.reddit.com" + p.permalink,
                "created_utc": int(p.created_utc),
            })

    return results