from datetime import datetime
from typing import Any, Optional

import httpx
from fastapi import HTTPException, status

from app.config import settings
from app.schemas.movie import MovieDetail, MovieSearchResult


TMDB_BASE_URL = "https://api.themoviedb.org/3"
IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"


def build_poster_url(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    return f"{IMAGE_BASE_URL}{path}"


def parse_year(release_date: Optional[str]) -> Optional[int]:
    if not release_date:
        return None

    try:
        return datetime.fromisoformat(release_date).year
    except ValueError:
        return None


async def tmdb_get(path: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    if not settings.TMDB_API_KEY and not settings.TMDB_ACCESS_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TMDB credentials are not configured",
        )

    request_params = {}
    if params:
        request_params.update(params)

    headers = {}
    if settings.TMDB_ACCESS_TOKEN:
        headers["Authorization"] = f"Bearer {settings.TMDB_ACCESS_TOKEN}"
    else:
        request_params["api_key"] = settings.TMDB_API_KEY

    try:
        async with httpx.AsyncClient(base_url=TMDB_BASE_URL, timeout=20.0) as client:
            response = await client.get(path, params=request_params, headers=headers)
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="TMDB API request timed out",
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"TMDB request failed: {str(exc)}",
        ) from exc

    if response.status_code == status.HTTP_401_UNAUTHORIZED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="TMDB API key or token is invalid",
        )

    if response.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Movie not found on TMDB",
        )

    if response.status_code >= 400:
        try:
            error_detail = response.json().get("status_message", "TMDB request failed")
        except Exception:
            error_detail = f"TMDB request failed with status {response.status_code}"
        
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=error_detail,
        )

    return response.json()


def detail_from_tmdb(data: dict[str, Any]) -> MovieDetail:
    return MovieDetail(
        tmdb_id=data["id"],
        title=data.get("title") or data.get("name") or "Untitled",
        year=parse_year(data.get("release_date")),
        poster_url=build_poster_url(data.get("poster_path")),
        overview=data.get("overview") or "",
        genres=[genre["name"] for genre in data.get("genres", []) if genre.get("name")],
        vote_average=float(data.get("vote_average") or 0),
        runtime=data.get("runtime"),
        original_language=data.get("original_language"),
    )


async def get_movie_details(tmdb_id: int) -> MovieDetail:
    data = await tmdb_get(f"/movie/{tmdb_id}")
    return detail_from_tmdb(data)


async def search_movies(query: str) -> list[MovieSearchResult]:
    if not query.strip():
        return []

    data = await tmdb_get("/search/movie", {"query": query})
    results = []
    
    # Create search results from the search response without making additional API calls
    for movie in data.get("results", [])[:10]:  # Limit to first 10 results
        try:
            result = MovieSearchResult(
                tmdb_id=movie["id"],
                title=movie.get("title") or movie.get("name") or "Untitled",
                year=parse_year(movie.get("release_date")),
                poster_url=build_poster_url(movie.get("poster_path")),
                overview=movie.get("overview") or "",
                genres=[],  # Genres not available in search results
                vote_average=float(movie.get("vote_average") or 0),
                runtime=None,  # Runtime not available in search results
                original_language=movie.get("original_language"),
            )
            results.append(result)
        except Exception as e:
            continue  # Skip movies that have issues

    return results
