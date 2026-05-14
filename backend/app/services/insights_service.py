"""Insights service for CineCircle - analytics and statistics."""

from datetime import datetime, timedelta
from typing import Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.dependencies.auth import user_to_response


async def get_genre_breakdown(room_id: str, db: AsyncIOMotorDatabase) -> list[dict]:
    """Get movie count by genre in the room."""
    pipeline = [
        {"$match": {"room_id": room_id}},
        {"$unwind": "$genres"},
        {
            "$group": {
                "_id": "$genres",
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"count": -1}},
    ]

    total_pipeline = [
        {"$match": {"room_id": room_id}},
        {"$group": {"_id": None, "total": {"$sum": 1}}},
    ]

    results = await db.room_movies.aggregate(pipeline).to_list(length=None)
    total_result = await db.room_movies.aggregate(total_pipeline).to_list(length=None)

    total = total_result[0]["total"] if total_result else 0

    genre_breakdown = []
    for item in results:
        genre_breakdown.append(
            {
                "genre": item["_id"],
                "count": item["count"],
                "percentage": round((item["count"] / total * 100), 1) if total > 0 else 0,
            }
        )

    return genre_breakdown


async def get_member_stats(room_id: str, db: AsyncIOMotorDatabase) -> list[dict]:
    """Get statistics for each member in the room."""
    # Get room members
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        return []

    member_stats = []

    for member_id in room.get("members", []):
        # Get user info
        user = await db.users.find_one({"_id": ObjectId(member_id)})
        if not user:
            continue

        # Movies added by this member
        movies_added = await db.room_movies.count_documents(
            {"room_id": room_id, "added_by": member_id}
        )

        # Movies watched by this member
        movies_watched = await db.room_movies.count_documents(
            {"room_id": room_id, "status": "watched", "added_by": member_id}
        )

        # Average rating given by this member
        avg_rating_pipeline = [
            {"$match": {"room_id": room_id, "user_id": member_id}},
            {"$group": {"_id": None, "avg": {"$avg": "$rating"}}},
        ]
        avg_rating_result = await db.reviews.aggregate(avg_rating_pipeline).to_list(
            length=None
        )
        avg_rating = (
            round(avg_rating_result[0]["avg"], 1) if avg_rating_result else 0
        )

        # Top genre (most reviews given in this genre)
        top_genre_pipeline = [
            {"$match": {"room_id": room_id, "user_id": member_id}},
            {
                "$lookup": {
                    "from": "room_movies",
                    "localField": "room_movie_id",
                    "foreignField": "_id",
                    "as": "movie",
                }
            },
            {"$unwind": "$movie"},
            {"$unwind": "$movie.genres"},
            {
                "$group": {
                    "_id": "$movie.genres",
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"count": -1}},
            {"$limit": 1},
        ]
        top_genre_result = await db.reviews.aggregate(top_genre_pipeline).to_list(
            length=None
        )
        top_genre = top_genre_result[0]["_id"] if top_genre_result else None

        # Total reviews written
        total_reviews = await db.reviews.count_documents(
            {"room_id": room_id, "user_id": member_id}
        )

        # Favorite mood tag
        fav_tag_pipeline = [
            {"$match": {"room_id": room_id, "user_id": member_id}},
            {"$unwind": "$mood_tags"},
            {
                "$group": {
                    "_id": "$mood_tags",
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"count": -1}},
            {"$limit": 1},
        ]
        fav_tag_result = await db.reviews.aggregate(fav_tag_pipeline).to_list(
            length=None
        )
        favorite_intent_tag = fav_tag_result[0]["_id"] if fav_tag_result else None

        member_stats.append(
            {
                "user": user_to_response(user),
                "movies_added": movies_added,
                "movies_watched": movies_watched,
                "avg_rating": avg_rating,
                "top_genre": top_genre,
                "total_reviews": total_reviews,
                "favorite_mood_tag": favorite_intent_tag,
            }
        )

    return member_stats


async def get_taste_compatibility(
    user1_id: str, user2_id: str, room_id: str, db: AsyncIOMotorDatabase
) -> dict:
    """Compare taste compatibility between two users."""
    # Find genres both rated highly (avg > 3.5)
    user1_genres_pipeline = [
        {"$match": {"room_id": room_id, "user_id": user1_id, "rating": {"$gt": 3.5}}},
        {
            "$lookup": {
                "from": "room_movies",
                "localField": "tmdb_id",
                "foreignField": "tmdb_id",
                "as": "movie",
            }
        },
        {"$unwind": "$movie"},
        {"$unwind": "$movie.genres"},
        {"$group": {"_id": "$movie.genres"}},
    ]

    user2_genres_pipeline = [
        {"$match": {"room_id": room_id, "user_id": user2_id, "rating": {"$gt": 3.5}}},
        {
            "$lookup": {
                "from": "room_movies",
                "localField": "tmdb_id",
                "foreignField": "tmdb_id",
                "as": "movie",
            }
        },
        {"$unwind": "$movie"},
        {"$unwind": "$movie.genres"},
        {"$group": {"_id": "$movie.genres"}},
    ]

    user1_genres = await db.reviews.aggregate(user1_genres_pipeline).to_list(
        length=None
    )
    user2_genres = await db.reviews.aggregate(user2_genres_pipeline).to_list(
        length=None
    )

    user1_genre_set = {g["_id"] for g in user1_genres}
    user2_genre_set = {g["_id"] for g in user2_genres}
    shared_genres = list(user1_genre_set.intersection(user2_genre_set))

    # Compare avg ratings on commonly watched movies
    common_movies_pipeline = [
        {
            "$facet": {
                "user1_movies": [
                    {"$match": {"room_id": room_id, "user_id": user1_id}},
                    {
                        "$group": {
                            "_id": "$tmdb_id",
                            "rating": {"$first": "$rating"},
                        }
                    },
                ],
                "user2_movies": [
                    {"$match": {"room_id": room_id, "user_id": user2_id}},
                    {
                        "$group": {
                            "_id": "$tmdb_id",
                            "rating": {"$first": "$rating"},
                        }
                    },
                ],
            }
        }
    ]

    common_result = await db.reviews.aggregate(common_movies_pipeline).to_list(
        length=None
    )

    if common_result:
        user1_movies = {m["_id"]: m["rating"] for m in common_result[0]["user1_movies"]}
        user2_movies = {m["_id"]: m["rating"] for m in common_result[0]["user2_movies"]}

        common_tmdb_ids = set(user1_movies.keys()).intersection(set(user2_movies.keys()))

        if common_tmdb_ids:
            rating_differences = [
                abs(user1_movies[tid] - user2_movies[tid]) for tid in common_tmdb_ids
            ]
            avg_rating_difference = round(sum(rating_differences) / len(rating_differences), 1)
        else:
            avg_rating_difference = 0
    else:
        avg_rating_difference = 0

    # Calculate compatibility score (0-100)
    # Based on shared genres (50%) and rating alignment (50%)
    shared_genre_score = (
        (len(shared_genres) / max(len(user1_genre_set), len(user2_genre_set), 1)) * 50
        if max(len(user1_genre_set), len(user2_genre_set), 1) > 0
        else 0
    )
    rating_alignment_score = max(0, 50 - (avg_rating_difference * 10))
    compatibility_score = round(shared_genre_score + rating_alignment_score, 1)

    return {
        "compatibility_score": compatibility_score,
        "shared_genres": shared_genres,
        "rating_difference": avg_rating_difference,
    }


async def get_room_highlights(room_id: str, db: AsyncIOMotorDatabase) -> dict:
    """Get room highlights and interesting statistics."""
    # Highest rated movie
    highest_rated_pipeline = [
        {"$match": {"room_id": room_id, "rating": {"$exists": True}}},
        {
            "$group": {
                "_id": "$tmdb_id",
                "avg_rating": {"$avg": "$rating"},
                "reviewer": {"$first": "$user_id"},
                "room_movie_id": {"$first": "$room_movie_id"},
            }
        },
        {"$sort": {"avg_rating": -1}},
        {"$limit": 1},
    ]

    highest_rated = await db.reviews.aggregate(highest_rated_pipeline).to_list(
        length=None
    )

    highest_rated_movie = None
    if highest_rated:
        movie = await db.room_movies.find_one(
            {"_id": ObjectId(highest_rated[0]["room_movie_id"])}
        )
        if movie:
            highest_rated_movie = {
                "title": movie.get("title"),
                "rating": highest_rated[0]["avg_rating"],
                "tmdb_id": movie.get("tmdb_id"),
            }

    # Most controversial movie (biggest rating spread)
    controversy_pipeline = [
        {"$match": {"room_id": room_id, "rating": {"$exists": True}}},
        {
            "$group": {
                "_id": "$tmdb_id",
                "ratings": {"$push": "$rating"},
                "room_movie_id": {"$first": "$room_movie_id"},
            }
        },
        {
            "$project": {
                "spread": {
                    "$subtract": [{"$max": "$ratings"}, {"$min": "$ratings"}]
                },
                "room_movie_id": 1,
            }
        },
        {"$sort": {"spread": -1}},
        {"$limit": 1},
    ]

    controversy = await db.reviews.aggregate(controversy_pipeline).to_list(length=None)

    most_controversial_movie = None
    if controversy:
        movie = await db.room_movies.find_one(
            {"_id": ObjectId(controversy[0]["room_movie_id"])}
        )
        if movie:
            most_controversial_movie = {
                "title": movie.get("title"),
                "rating_spread": controversy[0]["spread"],
                "tmdb_id": movie.get("tmdb_id"),
            }

    # Most added genre
    most_added_genre_pipeline = [
        {"$match": {"room_id": room_id}},
        {"$unwind": "$genres"},
        {"$group": {"_id": "$genres", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 1},
    ]

    most_added_genre_result = await db.room_movies.aggregate(
        most_added_genre_pipeline
    ).to_list(length=None)
    most_added_genre = most_added_genre_result[0]["_id"] if most_added_genre_result else None

    # Most active recommender
    most_active_pipeline = [
        {"$match": {"room_id": room_id}},
        {"$group": {"_id": "$added_by", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 1},
    ]

    most_active_result = await db.room_movies.aggregate(most_active_pipeline).to_list(
        length=None
    )

    most_active_recommender = None
    if most_active_result:
        user = await db.users.find_one({"_id": ObjectId(most_active_result[0]["_id"])})
        if user:
            most_active_recommender = {
                "user_id": str(user["_id"]),
                "username": user.get("username"),
                "movies_added": most_active_result[0]["count"],
            }

    # Total watch hours
    total_watch_hours_pipeline = [
        {"$match": {"room_id": room_id, "status": "watched", "runtime": {"$exists": True}}},
        {"$group": {"_id": None, "total_minutes": {"$sum": "$runtime"}}},
    ]

    watch_hours_result = await db.room_movies.aggregate(
        total_watch_hours_pipeline
    ).to_list(length=None)
    total_watch_hours = (
        round(watch_hours_result[0]["total_minutes"] / 60, 1)
        if watch_hours_result and watch_hours_result[0]["total_minutes"]
        else 0
    )

    # Fastest watched (added and watched quickest)
    fastest_watched_pipeline = [
        {"$match": {"room_id": room_id, "status": "watched", "watched_at": {"$exists": True}}},
        {
            "$project": {
                "title": 1,
                "tmdb_id": 1,
                "time_to_watch": {
                    "$subtract": ["$watched_at", "$added_at"]
                },
            }
        },
        {"$sort": {"time_to_watch": 1}},
        {"$limit": 1},
    ]

    fastest_watched_result = await db.room_movies.aggregate(
        fastest_watched_pipeline
    ).to_list(length=None)

    fastest_watched = None
    if fastest_watched_result:
        days_to_watch = fastest_watched_result[0]["time_to_watch"] / (1000 * 60 * 60 * 24)
        fastest_watched = {
            "title": fastest_watched_result[0]["title"],
            "tmdb_id": fastest_watched_result[0]["tmdb_id"],
            "days_to_watch": round(days_to_watch, 1),
        }

    return {
        "highest_rated_movie": highest_rated_movie,
        "most_controversial_movie": most_controversial_movie,
        "most_added_genre": most_added_genre,
        "most_active_recommender": most_active_recommender,
        "total_watch_hours": total_watch_hours,
        "fastest_watched": fastest_watched,
    }


async def get_watch_timeline(room_id: str, db: AsyncIOMotorDatabase) -> list[dict]:
    """Get movies watched per month for last 6 months."""
    six_months_ago = datetime.utcnow() - timedelta(days=180)

    timeline_pipeline = [
        {
            "$match": {
                "room_id": room_id,
                "status": "watched",
                "watched_at": {"$gte": six_months_ago},
            }
        },
        {
            "$group": {
                "_id": {
                    "$dateToString": {
                        "format": "%Y-%m",
                        "date": "$watched_at",
                    }
                },
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id": 1}},
    ]

    results = await db.room_movies.aggregate(timeline_pipeline).to_list(length=None)

    return [{"month": item["_id"], "count": item["count"]} for item in results]


async def get_recommendation_trust_score(room_id: str, db: AsyncIOMotorDatabase) -> list[dict]:
    """Get recommendation trust score for each member."""
    room = await db.rooms.find_one({"_id": ObjectId(room_id)})
    if not room:
        return []

    trust_scores = []

    for member_id in room.get("members", []):
        # Get user info
        user = await db.users.find_one({"_id": ObjectId(member_id)})
        if not user:
            continue

        # Get movies added by this member that have reviews
        movies_added = await db.room_movies.find(
            {"room_id": room_id, "added_by": member_id}
        ).to_list(length=None)

        if not movies_added:
            trust_scores.append(
                {
                    "user": user_to_response(user),
                    "avg_rating_received": 0,
                    "movies_recommended": 0,
                }
            )
            continue

        movie_ids = [m["_id"] for m in movies_added]

        # Get avg rating for reviews on these movies
        trust_pipeline = [
            {"$match": {"room_movie_id": {"$in": [str(mid) for mid in movie_ids]}}},
            {"$group": {"_id": None, "avg_rating": {"$avg": "$rating"}}},
        ]

        trust_result = await db.reviews.aggregate(trust_pipeline).to_list(length=None)

        avg_rating = round(trust_result[0]["avg_rating"], 1) if trust_result else 0

        trust_scores.append(
            {
                "user": user_to_response(user),
                "avg_rating_received": avg_rating,
                "movies_recommended": len(movies_added),
            }
        )

    # Sort by avg rating
    trust_scores.sort(key=lambda x: x["avg_rating_received"], reverse=True)

    return trust_scores


async def get_personal_insights(
    user_id: str, room_id: str, db: AsyncIOMotorDatabase
) -> dict:
    """Get personal insights for a user within a room."""
    # My genre breakdown
    my_genres_pipeline = [
        {
            "$match": {
                "room_id": room_id,
                "user_id": user_id,
            }
        },
        {
            "$lookup": {
                "from": "room_movies",
                "localField": "room_movie_id",
                "foreignField": "_id",
                "as": "movie",
            }
        },
        {"$unwind": "$movie"},
        {"$unwind": "$movie.genres"},
        {
            "$group": {
                "_id": "$movie.genres",
                "count": {"$sum": 1},
                "avg_rating": {"$avg": "$rating"},
            }
        },
        {"$sort": {"count": -1}},
    ]

    my_genres = await db.reviews.aggregate(my_genres_pipeline).to_list(length=None)

    genre_breakdown = [
        {
            "genre": g["_id"],
            "count": g["count"],
            "avg_rating": round(g["avg_rating"], 1),
        }
        for g in my_genres
    ]

    # My avg rating
    my_avg_pipeline = [
        {"$match": {"room_id": room_id, "user_id": user_id}},
        {"$group": {"_id": None, "avg": {"$avg": "$rating"}}},
    ]

    my_avg_result = await db.reviews.aggregate(my_avg_pipeline).to_list(length=None)
    my_avg_rating = round(my_avg_result[0]["avg"], 1) if my_avg_result else 0

    # My top mood tags
    my_tags_pipeline = [
        {"$match": {"room_id": room_id, "user_id": user_id}},
        {"$unwind": "$mood_tags"},
        {
            "$group": {
                "_id": "$mood_tags",
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"count": -1}},
        {"$limit": 5},
    ]

    my_tags_result = await db.reviews.aggregate(my_tags_pipeline).to_list(length=None)
    top_mood_tags = [
        {"tag": t["_id"], "count": t["count"]} for t in my_tags_result
    ]

    # My recommendation trust score
    my_movies = await db.room_movies.find(
        {"room_id": room_id, "added_by": user_id}
    ).to_list(length=None)

    if my_movies:
        movie_ids = [str(m["_id"]) for m in my_movies]
        my_trust_pipeline = [
            {"$match": {"room_movie_id": {"$in": movie_ids}}},
            {"$group": {"_id": None, "avg_rating": {"$avg": "$rating"}}},
        ]
        my_trust_result = await db.reviews.aggregate(my_trust_pipeline).to_list(
            length=None
        )
        my_recommendation_trust = (
            round(my_trust_result[0]["avg_rating"], 1) if my_trust_result else 0
        )
    else:
        my_recommendation_trust = 0

    # My watch streak (consecutive days with watched movies)
    my_watched_movies = await db.room_movies.find(
        {"room_id": room_id, "added_by": user_id, "status": "watched"}
    ).sort("watched_at", -1).to_list(length=None)

    watch_streak = 0
    if my_watched_movies:
        current_streak = 1
        for i in range(len(my_watched_movies) - 1):
            current = my_watched_movies[i]["watched_at"]
            next_movie = my_watched_movies[i + 1]["watched_at"]
            days_diff = (current - next_movie).days
            if days_diff <= 1:
                current_streak += 1
            else:
                break
        watch_streak = current_streak

    return {
        "genre_breakdown": genre_breakdown,
        "avg_rating": my_avg_rating,
        "top_mood_tags": top_mood_tags,
        "recommendation_trust_score": my_recommendation_trust,
        "watch_streak": watch_streak,
        "movies_added": len(my_movies),
        "movies_reviewed": await db.reviews.count_documents(
            {"room_id": room_id, "user_id": user_id}
        ),
    }
