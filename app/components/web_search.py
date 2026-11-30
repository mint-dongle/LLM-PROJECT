import logging
from ddgs import DDGS

logger = logging.getLogger(__name__)

def search_web(query, max_results=5):
    """Search DuckDuckGo and return clean web results."""
    if not query or not query.strip():
        return []
    try:
        result = DDGS(timeout=10).text(
            query.strip(),
            region = "in-en",
            safesearch = "moderate",
            max_results = max_results
        )
        sources = []
        seen_urls = set()

        for item in result or []:
            title = (item.get("title") or "").strip()  #webpage title extract, if missing - use empty str, remove unnecesary spaces
            url = (item.get("herf") or "").strip()
            snippet = (item.get("body") or "").strip()

            if not url.startswith(("http://","https://")):
                continue
            if url in seen_urls:
                continue
            seen_urls.add(url)

            sources.append({
                "title": title or "Web Source",
                "url": url ,
                "snippet": snippet
            })
        return sources
    except Exception:
        logger.exception("DuckDuckGo search failed")
        return []