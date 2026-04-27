"""Plex MCP server — movie and TV recommendations via the Plex API."""

from __future__ import annotations

import os
import random
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

import mcp.server.stdio
import mcp.types as types
from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from plexapi.exceptions import NotFound, Unauthorized
from plexapi.myplex import MyPlexAccount
from plexapi.server import PlexServer

# ---------------------------------------------------------------------------
# Server setup
# ---------------------------------------------------------------------------

server = Server("plex-mcp")

# ---------------------------------------------------------------------------
# Plex connection helpers
# ---------------------------------------------------------------------------


def _get_server() -> PlexServer:
    """Return an authenticated PlexServer instance from environment variables."""
    base_url = os.environ.get("PLEX_URL", "").rstrip("/")
    token = os.environ.get("PLEX_TOKEN", "")

    if not base_url or not token:
        raise ValueError(
            "PLEX_URL and PLEX_TOKEN environment variables must be set. "
            "Find your token at: https://support.plex.tv/articles/204059436"
        )

    return PlexServer(base_url, token)


def _fmt_duration(ms: int) -> str:
    if not ms:
        return "Unknown"
    total_secs = ms // 1000
    h, rem = divmod(total_secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m}m" if h else f"{m}m {s}s"


def _movie_dict(movie: Any) -> dict:
    return {
        "title": movie.title,
        "year": movie.year,
        "rating": movie.rating,
        "audience_rating": movie.audienceRating,
        "duration": _fmt_duration(movie.duration),
        "genres": [g.tag for g in (movie.genres or [])],
        "directors": [d.tag for d in (movie.directors or [])],
        "actors": [a.tag for a in (movie.actors or [])[:5]],
        "summary": (movie.summary or "")[:300],
        "added_at": movie.addedAt.isoformat() if movie.addedAt else None,
        "last_viewed": movie.lastViewedAt.isoformat() if movie.lastViewedAt else None,
        "view_count": movie.viewCount or 0,
        "key": movie.key,
    }


def _show_dict(show: Any) -> dict:
    return {
        "title": show.title,
        "year": show.year,
        "rating": show.rating,
        "audience_rating": show.audienceRating,
        "genres": [g.tag for g in (show.genres or [])],
        "seasons": show.childCount,
        "episodes": show.leafCount,
        "summary": (show.summary or "")[:300],
        "added_at": show.addedAt.isoformat() if show.addedAt else None,
        "last_viewed": show.lastViewedAt.isoformat() if show.lastViewedAt else None,
        "view_count": show.viewCount or 0,
        "key": show.key,
    }


def _episode_dict(ep: Any) -> dict:
    return {
        "show": ep.grandparentTitle,
        "season": ep.seasonNumber,
        "episode": ep.index,
        "title": ep.title,
        "duration": _fmt_duration(ep.duration),
        "summary": (ep.summary or "")[:200],
        "last_viewed": ep.lastViewedAt.isoformat() if ep.lastViewedAt else None,
        "key": ep.key,
    }


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------


@server.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="get_libraries",
            description="List all Plex libraries with type and item count.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="get_recently_added",
            description="Return recently added movies or TV shows.",
            inputSchema={
                "type": "object",
                "properties": {
                    "library_type": {
                        "type": "string",
                        "enum": ["movie", "show", "all"],
                        "description": "Filter by content type (default: all)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Number of items to return (default: 20, max: 50)",
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="get_on_deck",
            description="Return On Deck items — content the user is currently watching.",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of items to return (default: 10)",
                    }
                },
                "required": [],
            },
        ),
        types.Tool(
            name="search_library",
            description="Search movies and TV shows in the Plex library by title.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search term"},
                    "library_type": {
                        "type": "string",
                        "enum": ["movie", "show", "all"],
                        "description": "Limit search to a specific type (default: all)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max results (default: 10)",
                    },
                },
                "required": ["query"],
            },
        ),
        types.Tool(
            name="get_item_details",
            description="Get full details for a movie or TV show by title.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Exact or partial title"},
                    "library_type": {
                        "type": "string",
                        "enum": ["movie", "show"],
                        "description": "Content type (default: movie)",
                    },
                },
                "required": ["title"],
            },
        ),
        types.Tool(
            name="get_recommendations",
            description=(
                "Generate personalised movie or TV show recommendations based on "
                "the user's watch history, top-rated items, and favourite genres/directors/actors."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "content_type": {
                        "type": "string",
                        "enum": ["movie", "show"],
                        "description": "Recommend movies or TV shows (default: movie)",
                    },
                    "based_on": {
                        "type": "string",
                        "description": (
                            "Optional: title of a specific movie/show to base "
                            "recommendations on (similar genre/director/cast)"
                        ),
                    },
                    "genre": {
                        "type": "string",
                        "description": "Optional: filter recommendations by genre",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Number of recommendations (default: 10)",
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="get_watch_history",
            description="Return the user's watch history, most recent first.",
            inputSchema={
                "type": "object",
                "properties": {
                    "content_type": {
                        "type": "string",
                        "enum": ["movie", "show", "all"],
                        "description": "Filter by content type (default: all)",
                    },
                    "days": {
                        "type": "integer",
                        "description": "Limit to the last N days (default: 30)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max results (default: 20)",
                    },
                },
                "required": [],
            },
        ),
        types.Tool(
            name="get_library_stats",
            description="Return summary statistics for the Plex library.",
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        types.Tool(
            name="get_unwatched",
            description="Return unwatched movies or shows, optionally filtered by genre.",
            inputSchema={
                "type": "object",
                "properties": {
                    "content_type": {
                        "type": "string",
                        "enum": ["movie", "show"],
                        "description": "Content type (default: movie)",
                    },
                    "genre": {
                        "type": "string",
                        "description": "Optional genre filter",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Max results (default: 20)",
                    },
                },
                "required": [],
            },
        ),
    ]


# ---------------------------------------------------------------------------
# Tool call handler
# ---------------------------------------------------------------------------


@server.call_tool()
async def call_tool(
    name: str, arguments: dict
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    try:
        result = await _dispatch(name, arguments)
    except (ValueError, Unauthorized) as exc:
        result = {"error": str(exc)}
    except NotFound:
        result = {"error": "Item not found in Plex library."}
    except Exception as exc:  # noqa: BLE001
        result = {"error": f"Unexpected error: {exc}"}

    import json

    return [types.TextContent(type="text", text=json.dumps(result, indent=2, default=str))]


async def _dispatch(name: str, args: dict) -> Any:
    plex = _get_server()

    if name == "get_libraries":
        return _tool_get_libraries(plex)
    elif name == "get_recently_added":
        return _tool_recently_added(plex, args)
    elif name == "get_on_deck":
        return _tool_on_deck(plex, args)
    elif name == "search_library":
        return _tool_search(plex, args)
    elif name == "get_item_details":
        return _tool_item_details(plex, args)
    elif name == "get_recommendations":
        return _tool_recommendations(plex, args)
    elif name == "get_watch_history":
        return _tool_watch_history(plex, args)
    elif name == "get_library_stats":
        return _tool_library_stats(plex)
    elif name == "get_unwatched":
        return _tool_unwatched(plex, args)
    else:
        raise ValueError(f"Unknown tool: {name}")


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------


def _tool_get_libraries(plex: PlexServer) -> dict:
    libs = []
    for lib in plex.library.sections():
        libs.append(
            {
                "name": lib.title,
                "type": lib.type,
                "count": lib.totalSize,
            }
        )
    return {"libraries": libs, "total": len(libs)}


def _tool_recently_added(plex: PlexServer, args: dict) -> dict:
    limit = min(int(args.get("limit", 20)), 50)
    library_type = args.get("library_type", "all")
    items = []

    for lib in plex.library.sections():
        if lib.type == "movie" and library_type in ("movie", "all"):
            for m in lib.recentlyAdded(maxresults=limit):
                items.append({"type": "movie", **_movie_dict(m)})
        elif lib.type == "show" and library_type in ("show", "all"):
            for s in lib.recentlyAdded(maxresults=limit):
                items.append({"type": "show", **_show_dict(s)})

    items.sort(key=lambda x: x.get("added_at") or "", reverse=True)
    return {"recently_added": items[:limit]}


def _tool_on_deck(plex: PlexServer, args: dict) -> dict:
    limit = int(args.get("limit", 10))
    on_deck = []

    for item in plex.library.onDeck()[:limit]:
        if item.type == "movie":
            on_deck.append({"type": "movie", **_movie_dict(item)})
        elif item.type == "episode":
            on_deck.append({"type": "episode", **_episode_dict(item)})

    return {"on_deck": on_deck}


def _tool_search(plex: PlexServer, args: dict) -> dict:
    query = args["query"]
    library_type = args.get("library_type", "all")
    limit = int(args.get("limit", 10))
    results = []

    for lib in plex.library.sections():
        if lib.type == "movie" and library_type in ("movie", "all"):
            for m in lib.search(query)[:limit]:
                results.append({"type": "movie", **_movie_dict(m)})
        elif lib.type == "show" and library_type in ("show", "all"):
            for s in lib.search(query)[:limit]:
                results.append({"type": "show", **_show_dict(s)})

    return {"results": results[:limit], "query": query}


def _tool_item_details(plex: PlexServer, args: dict) -> dict:
    title = args["title"]
    lib_type = args.get("library_type", "movie")

    for lib in plex.library.sections():
        if lib.type != lib_type:
            continue
        results = lib.search(title)
        if results:
            item = results[0]
            if lib_type == "movie":
                return _movie_dict(item)
            else:
                d = _show_dict(item)
                # Add season breakdown
                d["season_details"] = [
                    {
                        "season": s.seasonNumber,
                        "episodes": s.leafCount,
                        "title": s.title,
                    }
                    for s in item.seasons()
                ]
                return d

    return {"error": f"'{title}' not found as a {lib_type}."}


def _tool_recommendations(plex: PlexServer, args: dict) -> dict:
    content_type = args.get("content_type", "movie")
    based_on = args.get("based_on")
    genre_filter = (args.get("genre") or "").lower()
    limit = int(args.get("limit", 10))

    # Gather all items of the requested type
    all_items: list[Any] = []
    for lib in plex.library.sections():
        if lib.type == content_type:
            all_items.extend(lib.all())

    if not all_items:
        return {"error": f"No {content_type} libraries found."}

    # Build preference profile from watch history
    watched = [i for i in all_items if (i.viewCount or 0) > 0]
    unwatched = [i for i in all_items if (i.viewCount or 0) == 0]

    # Score genres, directors/creators, actors from watched items
    genre_counts: Counter = Counter()
    director_counts: Counter = Counter()
    actor_counts: Counter = Counter()
    highly_rated: list[Any] = []

    for item in watched:
        weight = 1 + (item.viewCount or 0)
        for g in item.genres or []:
            genre_counts[g.tag] += weight
        if content_type == "movie":
            for d in item.directors or []:
                director_counts[d.tag] += weight
        for a in (item.actors or [])[:5]:
            actor_counts[a.tag] += weight
        if (item.rating or 0) >= 7.5 or (item.audienceRating or 0) >= 7.5:
            highly_rated.append(item)

    # If based_on is supplied, seed preferences from that title
    seed_item = None
    if based_on:
        for lib in plex.library.sections():
            if lib.type == content_type:
                results = lib.search(based_on)
                if results:
                    seed_item = results[0]
                    break
        if seed_item:
            for g in seed_item.genres or []:
                genre_counts[g.tag] += 5
            if content_type == "movie":
                for d in seed_item.directors or []:
                    director_counts[d.tag] += 5
            for a in (seed_item.actors or [])[:5]:
                actor_counts[a.tag] += 5

    top_genres = {g for g, _ in genre_counts.most_common(5)}
    top_directors = {d for d, _ in director_counts.most_common(5)}
    top_actors = {a for a, _ in actor_counts.most_common(10)}

    def _score(item: Any) -> float:
        score = 0.0
        item_genres = {g.tag for g in (item.genres or [])}
        score += len(item_genres & top_genres) * 3
        if content_type == "movie":
            item_dirs = {d.tag for d in (item.directors or [])}
            score += len(item_dirs & top_directors) * 4
        item_actors = {a.tag for a in (item.actors or [])[:5]}
        score += len(item_actors & top_actors) * 2
        score += (item.rating or 0) * 0.5
        score += (item.audienceRating or 0) * 0.3
        # Small random jitter so repeated calls give variety
        score += random.uniform(0, 0.5)
        return score

    # Apply genre filter if requested
    candidates = unwatched
    if genre_filter:
        candidates = [
            i for i in candidates if any(genre_filter in g.tag.lower() for g in (i.genres or []))
        ]

    # Sort by preference score
    candidates.sort(key=_score, reverse=True)

    recs = candidates[:limit]
    if not recs:
        # Fall back to top-rated unwatched regardless of genre
        recs = sorted(unwatched, key=_score, reverse=True)[:limit]

    serialise = _movie_dict if content_type == "movie" else _show_dict
    result: dict[str, Any] = {
        "content_type": content_type,
        "recommendations": [serialise(r) for r in recs],
        "preference_profile": {
            "top_genres": list(top_genres),
            "top_directors": list(top_directors) if content_type == "movie" else [],
            "top_actors": list(top_actors),
            "watched_count": len(watched),
            "unwatched_count": len(unwatched),
        },
    }
    if seed_item:
        result["based_on"] = seed_item.title
    return result


def _tool_watch_history(plex: PlexServer, args: dict) -> dict:
    content_type = args.get("content_type", "all")
    days = int(args.get("days", 30))
    limit = int(args.get("limit", 20))
    cutoff = datetime.now() - timedelta(days=days)

    history = []
    for lib in plex.library.sections():
        if lib.type == "movie" and content_type in ("movie", "all"):
            for m in lib.all():
                if m.lastViewedAt and m.lastViewedAt >= cutoff:
                    history.append({"type": "movie", "last_viewed": m.lastViewedAt, **_movie_dict(m)})
        elif lib.type == "show" and content_type in ("show", "all"):
            for show in lib.all():
                for ep in show.watched():
                    if ep.lastViewedAt and ep.lastViewedAt >= cutoff:
                        history.append(
                            {"type": "episode", "last_viewed": ep.lastViewedAt, **_episode_dict(ep)}
                        )

    history.sort(key=lambda x: x.get("last_viewed") or datetime.min, reverse=True)
    return {"watch_history": history[:limit], "days": days}


def _tool_library_stats(plex: PlexServer) -> dict:
    stats: dict[str, Any] = {"libraries": []}
    total_movies = 0
    total_shows = 0
    total_episodes = 0

    for lib in plex.library.sections():
        entry: dict[str, Any] = {"name": lib.title, "type": lib.type}
        if lib.type == "movie":
            movies = lib.all()
            watched = sum(1 for m in movies if (m.viewCount or 0) > 0)
            genres: Counter = Counter()
            for m in movies:
                for g in m.genres or []:
                    genres[g.tag] += 1
            entry.update(
                {
                    "total": len(movies),
                    "watched": watched,
                    "unwatched": len(movies) - watched,
                    "top_genres": dict(genres.most_common(5)),
                }
            )
            total_movies += len(movies)
        elif lib.type == "show":
            shows = lib.all()
            entry.update(
                {
                    "total_shows": len(shows),
                    "total_episodes": sum(s.leafCount for s in shows),
                }
            )
            total_shows += len(shows)
            total_episodes += entry["total_episodes"]
        stats["libraries"].append(entry)

    stats["summary"] = {
        "total_movies": total_movies,
        "total_shows": total_shows,
        "total_episodes": total_episodes,
    }
    return stats


def _tool_unwatched(plex: PlexServer, args: dict) -> dict:
    content_type = args.get("content_type", "movie")
    genre_filter = (args.get("genre") or "").lower()
    limit = int(args.get("limit", 20))
    items = []

    for lib in plex.library.sections():
        if lib.type != content_type:
            continue
        for item in lib.all():
            if (item.viewCount or 0) > 0:
                continue
            if genre_filter and not any(
                genre_filter in g.tag.lower() for g in (item.genres or [])
            ):
                continue
            items.append(item)

    # Sort by audience rating descending so best stuff surfaces first
    items.sort(key=lambda x: (x.audienceRating or x.rating or 0), reverse=True)

    serialise = _movie_dict if content_type == "movie" else _show_dict
    return {
        "content_type": content_type,
        "unwatched": [serialise(i) for i in items[:limit]],
        "total_unwatched": len(items),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


async def _run() -> None:
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="plex-mcp",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


def main() -> None:
    import asyncio

    asyncio.run(_run())


if __name__ == "__main__":
    main()
