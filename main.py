import os, asyncio, csv, re
from dotenv import load_dotenv
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any

from ig import IGClient
from filtering import Profile, is_coach_like, detect_niches, score
from exporters import export_csv, export_google_sheets

load_dotenv()

IG_SESSIONID = os.getenv("IG_SESSIONID") or None
IG_USERNAME = os.getenv("IG_USERNAME") or None
IG_PASSWORD = os.getenv("IG_PASSWORD") or None
HTTP_PROXY = os.getenv("HTTP_PROXY") or None

WORKERS = int(os.getenv("WORKERS", "4"))
MAX_FOLLOWERS_PER_SEED = int(os.getenv("MAX_FOLLOWERS_PER_SEED", "300"))
POSTS_PER_SEED = int(os.getenv("POSTS_PER_SEED", "3"))
LIKERS_PER_POST = int(os.getenv("LIKERS_PER_POST", "200"))
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")

GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")
GOOGLE_SHEET_TAB = os.getenv("GOOGLE_SHEET_TAB", "SDR_Leads_Today")

SEEDS_CSV = os.getenv("SEEDS_CSV", "seeds.csv")

def read_seeds(path: str) -> List[str]:
    df = pd.read_csv(path)
    handles = []
    for h in df["handle"].tolist():
        h = str(h).strip()
        if h.startswith("http"):
            h = h.rstrip("/").split("/")[-1]
        if h.startswith("@"):
            h = h[1:]
        handles.append(h)
    return list(dict.fromkeys(handles))

async def collect_from_seed(client: IGClient, handle: str) -> List[str]:
    users = set()
    print(f"[seed] {handle}: followers & likers ...")
    try:
        followers = await client.get_followers(handle, limit=MAX_FOLLOWERS_PER_SEED)
        users.update(followers)
    except Exception as e:
        print(f"[warn] followers failed for {handle}: {e}")
    try:
        likers = await client.get_recent_post_likers(handle, posts=POSTS_PER_SEED, likers_per_post=LIKERS_PER_POST)
        users.update(likers)
    except Exception as e:
        print(f"[warn] likers failed for {handle}: {e}")
    return list(users)

async def enrich_profiles(client: IGClient, usernames: List[str]) -> List[Dict[str, Any]]:
    rows = []
    for i, u in enumerate(usernames, 1):
        try:
            prof = await client.get_profile(u)
            rows.append(prof)
        except Exception as e:
            print(f"[warn] profile failed for {u}: {e}")
        if i % 25 == 0:
            print(f"  enriched {i}/{len(usernames)}...")
    return rows

def filter_and_score(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    seen = set()
    for r in rows:
        username = r.get("username")
        if not username or username in seen:
            continue
        seen.add(username)
        p = Profile(
            username=username,
            full_name=r.get("full_name"),
            bio=r.get("bio_snippet"),
            website=r.get("website"),
            followers=r.get("followers"),
            email=None
        )
        if is_coach_like(p):
            niches = detect_niches(p)
            if niches:
                r["niches"] = " | ".join(niches)
                r["score"] = score(p)
                r["profile_url"] = f"https://instagram.com/{username}"
                out.append(r)
    # Sort by score desc, followers desc
    out.sort(key=lambda x: (x.get("score", 0), x.get("followers") or 0), reverse=True)
    return out

async def main():
    seeds = read_seeds(SEEDS_CSV)
    client = IGClient(sessionid=IG_SESSIONID, username=IG_USERNAME, password=IG_PASSWORD, proxy=HTTP_PROXY)

    all_users = set()
    for s in seeds:
        users = await collect_from_seed(client, s)
        all_users.update(users)
        print(f"[seed] {s} -> {len(users)} usernames (cum {len(all_users)})")

    usernames = list(all_users)
    print(f"[total usernames] {len(usernames)}")

    enriched = await enrich_profiles(client, usernames)
    print(f"[enriched] {len(enriched)}")

    filtered = filter_and_score(enriched)
    print(f"[filtered ICP] {len(filtered)}")

    csv_path = export_csv(filtered, OUTPUT_DIR)
    print(f"[csv] {csv_path}")

    if GOOGLE_SHEET_ID:
        export_google_sheets(filtered, GOOGLE_SHEET_ID, GOOGLE_SHEET_TAB)
        print(f"[sheets] Updated {GOOGLE_SHEET_ID} / {GOOGLE_SHEET_TAB}")

if __name__ == "__main__":
    asyncio.run(main())
