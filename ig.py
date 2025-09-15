from __future__ import annotations
import asyncio, os, re, time, httpx
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from playwright.async_api import async_playwright

IG_BASE = "https://www.instagram.com"

class IGClient:
    def __init__(self, sessionid: Optional[str] = None, username: Optional[str] = None, password: Optional[str] = None, proxy: Optional[str] = None):
        self.sessionid = sessionid
        self.username = username
        self.password = password
        self.proxy = proxy

    async def _browser(self):
        pw = await async_playwright().start()
        browser = await pw.chromium.launch(headless=True, proxy={"server": self.proxy} if self.proxy else None)
        context = await browser.new_context()
        page = await context.new_page()
        # Auth via sessionid cookie if provided
        if self.sessionid:
            await context.add_cookies([{
                "name": "sessionid",
                "value": self.sessionid,
                "domain": ".instagram.com",
                "path": "/",
                "httpOnly": True,
                "secure": True,
                "sameSite": "None"
            }])
        return pw, browser, context, page

    async def get_followers(self, handle: str, limit: int = 300) -> List[str]:
        # Lightweight method: visit the followers dialog and scroll.
        pw, browser, context, page = await self._browser()
        usernames = set()
        try:
            await page.goto(f"{IG_BASE}/{handle.strip('@')}/", wait_until="networkidle")
            # Try opening followers list
            await page.click('a[href$="/followers/"]', timeout=10000)
            # Scroll the dialog to load users
            scrolls, max_scrolls = 0, max(5, limit // 50)
            while len(usernames) < limit and scrolls < max_scrolls:
                await page.wait_for_selector("div[role=dialog] li a:not([href^='/accounts/'])", timeout=10000)
                items = await page.query_selector_all("div[role=dialog] li a[role='link']")
                for a in items:
                    href = await a.get_attribute("href")
                    if href and href.startswith("/") and len(usernames) < limit:
                        parts = href.strip("/").split("/")
                        if len(parts) >= 1 and parts[0] and parts[0] not in ("explore","reels","p"):
                            usernames.add(parts[0])
                await page.mouse.wheel(0, 2500)
                await page.wait_for_timeout(1200)
                scrolls += 1
        finally:
            await browser.close()
            await pw.stop()
        return list(usernames)[:limit]

    async def get_recent_post_likers(self, handle: str, posts: int = 3, likers_per_post: int = 200) -> List[str]:
        pw, browser, context, page = await self._browser()
        users = set()
        try:
            await page.goto(f"{IG_BASE}/{handle.strip('@')}/", wait_until="networkidle")
            # Open grid, collect first N posts
            thumbs = await page.query_selector_all("article a[href*='/p/']")
            post_links = []
            for t in thumbs[:posts]:
                href = await t.get_attribute("href")
                if href: post_links.append(urljoin(IG_BASE, href))
            for link in post_links:
                await page.goto(link, wait_until="networkidle")
                # Open likes dialog if available
                try:
                    await page.click("a[href$='/liked_by/']", timeout=5000)
                except:
                    continue
                scrolls, max_scrolls = 0, max(5, likers_per_post // 50)
                while len(users) < likers_per_post and scrolls < max_scrolls:
                    items = await page.query_selector_all("div[role=dialog] a[role='link'][href^='/']")
                    for a in items:
                        href = await a.get_attribute("href")
                        if href and href.startswith("/"):
                            uname = href.strip("/").split("/")[0]
                            if uname and uname not in ("reels","p","explore"):
                                users.add(uname)
                    await page.mouse.wheel(0, 2500)
                    await page.wait_for_timeout(1000)
                    scrolls += 1
        finally:
            await browser.close()
            await pw.stop()
        return list(users)

    async def get_profile(self, username: str) -> Dict[str, Any]:
        # Public HTML parse for basic fields (bio, name, website, followers where possible)
        pw, browser, context, page = await self._browser()
        data: Dict[str, Any] = {"username": username}
        try:
            await page.goto(f"{IG_BASE}/{username}/", wait_until="domcontentloaded")
            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            # Try OpenGraph tags or JSON data
            full_name = soup.find("meta", property="og:title")
            if full_name and full_name.get("content"):
                data["full_name"] = full_name.get("content").split("•")[0].strip()
            bio_tag = soup.find("meta", property="og:description")
            if bio_tag and bio_tag.get("content"):
                data["bio_snippet"] = bio_tag.get("content")
            # Try to find website in bio area (best-effort)
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if href.startswith("http") and "instagram.com" not in href:
                    data.setdefault("website", href)
                    break
            # followers (best-effort: look for aria-label)
            label = soup.select_one("ul li a span[title]")
            if label and label.get("title"):
                try:
                    data["followers"] = int(label.get("title").replace(",", ""))
                except:
                    pass
        finally:
            await browser.close()
            await pw.stop()
        return data
