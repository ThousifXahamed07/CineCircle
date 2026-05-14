# 🎬 CineCircle

A collaborative movie-watching social network where friends can create rooms, share movie recommendations, watch together, and review movies as a community.

## ✨ Features

- 👥 **Social Rooms**: Create or join movie watching rooms with friends
- 🎥 **Movie Discovery**: Search and add movies from TMDB (The Movie Database)
- ⭐ **Reviews & Ratings**: Rate movies and share your thoughts with room members
- 🎭 **Mood Tags**: Tag reviews with emotions (inspiring, funny, thrilling, etc.)
- 📊 **Insights & Analytics**: Get community statistics and personal viewing habits
- 🔐 **Secure Authentication**: Email/password and Google OAuth support
- 🎯 **Movie Status Tracking**: Mark movies as watched, watchlist, or interested
- 📱 **Real-time Collaboration**: See what others are watching and their reviews

## 🏗️ Architecture

### Tech Stack

**Backend:**
- **Framework**: FastAPI (Python)
- **Database**: MongoDB Atlas (Cloud)
- **Authentication**: JWT (JSON Web Tokens)
- **API Integration**: TMDB API, Google OAuth
- **Async**: AsyncIO with Motor (async MongoDB driver)
- **Rate Limiting**: SlowAPI
- **Validation**: Pydantic

**Key Libraries:**
- `fastapi` - Modern web framework
- `motor` - Async MongoDB driver
- `python-jose` - JWT token handling
- `httpx` - Async HTTP client
- `authlib` - OAuth support
- `pydantic-settings` - Configuration management

## 📋 Prerequisites

- Python 3.10+
- MongoDB Atlas account (free tier available)
- TMDB API key
- Google OAuth credentials (optional)

## 🚀 Quick Start

### 1. Clone and Setup

```bash
# Clone the repository
git clone <repository-url>
cd CineCircle

# Create Python virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On macOS/Linux
# or
.venv\Scripts\activate  # On Windows
```

### 2. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3. Configure Environment Variables

```bash
# Copy the example file
cp .env.example .env

# Edit .env and add your credentials
nano .env
```

**Required values:**
- `MONGODB_URL` - MongoDB Atlas connection string
- `SECRET_KEY` - Generate with: `openssl rand -hex 32`
- `TMDB_API_KEY` - From https://www.themoviedb.org/settings/api
- `TMDB_ACCESS_TOKEN` - From TMDB API settings
- `GOOGLE_CLIENT_ID` & `GOOGLE_CLIENT_SECRET` - From Google Cloud Console

### 4. Run the Backend

```bash
cd backend
python -m uvicorn app.main:app --reload
```

The API will be available at: `http://127.0.0.1:8000`

**API Documentation:**
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

### 5. Test with Postman

1. Import the collection: `backend/CineCircle_API.postman_collection.json`
2. Follow the guide: `backend/POSTMAN_GUIDE.md`
3. Start testing endpoints!

## 📚 Project Structure

```
CineCircle/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app & startup logic
│   │   ├── config.py            # Configuration & settings
│   │   ├── database.py          # MongoDB connection
│   │   ├── exceptions.py        # Custom exceptions
│   │   ├── dependencies/        # Dependency injection
│   │   ├── routers/             # API route handlers
│   │   │   ├── auth.py          # Authentication endpoints
│   │   │   ├── rooms.py         # Room management
│   │   │   ├── movies.py        # Movie operations
│   │   │   └── insights.py      # Analytics endpoints
│   │   ├── services/            # Business logic
│   │   │   ├── auth_service.py
│   │   │   ├── tmdb_service.py  # TMDB API integration
│   │   │   ├── review_service.py
│   │   │   └── insights_service.py
│   │   ├── schemas/             # Pydantic models
│   │   └── utils/               # Helper utilities
│   ├── requirements.txt         # Python dependencies
│   ├── CineCircle_API.postman_collection.json
│   └── POSTMAN_GUIDE.md
├── .env.example                 # Environment template
└── README.md                    # This file
```

## 🔌 API Endpoints

### Authentication
```
POST   /api/auth/register          - Create new account
POST   /api/auth/login             - Login with email/password
POST   /api/auth/google            - Login with Google
GET    /api/auth/me                - Get current user profile
```

### Rooms
```
POST   /api/rooms                  - Create new room
GET    /api/rooms                  - List your rooms
GET    /api/rooms/{room_id}        - Get room details
POST   /api/rooms/join             - Join room by invite code
GET    /api/rooms/{room_id}/members - List room members
DELETE /api/rooms/{room_id}/leave   - Leave room
```

### Movies
```
GET    /api/movies/search          - Search TMDB for movies
POST   /api/rooms/{room_id}/movies - Add movie to room
GET    /api/rooms/{room_id}/movies - List room movies (paginated)
GET    /api/rooms/{room_id}/movies/{movie_id} - Get movie details
PATCH  /api/rooms/{room_id}/movies/{movie_id}/status - Update status
DELETE /api/rooms/{room_id}/movies/{movie_id} - Remove movie
```

### Reviews
```
POST   /api/rooms/{room_id}/movies/{movie_id}/reviews - Create review
GET    /api/rooms/{room_id}/movies/{movie_id}/reviews - Get reviews
PUT    /api/rooms/{room_id}/movies/{movie_id}/reviews/{review_id} - Update
DELETE /api/rooms/{room_id}/movies/{movie_id}/reviews/{review_id} - Delete
GET    /api/reviews/me             - Get your reviews
```

### Insights
```
GET    /api/rooms/{room_id}/insights - Room statistics
GET    /api/rooms/{room_id}/insights/me - Your personal stats
```

### Health
```
GET    /health                     - Health check
GET    /                           - API status
```

## 🔐 Authentication

The API uses **JWT (JSON Web Tokens)** for authentication.

### How it works:
1. Register or Login to get an `access_token`
2. Include token in request header: `Authorization: Bearer {access_token}`
3. Token expires after configured time (default: 7 days)

### Example:
```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
     http://127.0.0.1:8000/api/auth/me
```

## 🧪 Testing

### Run Tests
```bash
cd backend
pytest tests/
```

### Test Files
- `test_mongodb_connection.py` - Database connectivity
- `test_movie_api_endpoints.py` - Movie endpoints
- `test_reviews.py` - Review functionality
- `test_rooms.py` - Room management
- `test_insights.py` - Analytics features

## 🐛 Troubleshooting

### "Cannot connect to MongoDB"
- Verify `MONGODB_URL` is correct
- Check MongoDB Atlas IP whitelist
- Ensure network connection is working

### "TMDB API errors"
- Verify `TMDB_API_KEY` is valid
- Check TMDB API rate limits (40 requests/10 seconds)
- Ensure internet connection is working

### "401 Unauthorized"
- Token might have expired
- Re-login to get a new token
- Verify token format in header

### "422 Unprocessable Entity"
- Check request body format
- Ensure all required fields are present
- Verify data types match schema

## 📖 Environment Variables Reference

```bash
# MongoDB Configuration
MONGODB_URL=mongodb+srv://user:pass@cluster.mongodb.net/?appName=app
DB_NAME=cinecircle

# JWT Configuration
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080

# TMDB API
TMDB_API_KEY=your-api-key-here
TMDB_ACCESS_TOKEN=your-access-token-here

# Google OAuth (Optional)
GOOGLE_CLIENT_ID=your-client-id-here
GOOGLE_CLIENT_SECRET=your-client-secret-here
```

## 🚦 Rate Limiting

The API implements rate limiting to prevent abuse:
- **Login**: 5 requests per minute
- **Search**: 30 requests per minute
- **General**: 100 requests per minute

## 📊 Database Schema

### Users Collection
```javascript
{
  _id: ObjectId,
  email: String (unique),
  username: String,
  hashed_password: String,
  avatar_url: String,
  google_id: String,
  created_at: Date,
  rooms: [String]  // room IDs
}
```

### Rooms Collection
```javascript
{
  _id: ObjectId,
  name: String,
  created_by: String (user ID),
  members: [String] (user IDs),
  invite_code: String (unique),
  cover_emoji: String,
  created_at: Date
}
```

### Room Movies Collection
```javascript
{
  _id: ObjectId,
  room_id: String,
  tmdb_id: Number,
  title: String,
  poster_url: String,
  overview: String,
  status: String (watchlist/interested/watched),
  added_by: String (user ID),
  added_at: Date
}
```

### Reviews Collection
```javascript
{
  _id: ObjectId,
  room_movie_id: String,
  user_id: String,
  rating: Number (1-5),
  text: String,
  mood_tags: [String],
  created_at: Date,
  updated_at: Date
}
```

## 🛠️ Development

### Code Structure Best Practices

- **Routers**: Handle HTTP requests and responses
- **Services**: Contain business logic
- **Schemas**: Validate request/response data with Pydantic
- **Dependencies**: Handle authentication and database access
- **Exceptions**: Custom error handling

### Adding New Endpoints

1. Create route in appropriate router file
2. Define Pydantic schema in `schemas/`
3. Add business logic in `services/` if needed
4. Add authentication dependency if required
5. Update Postman collection
6. Write tests in `tests/`

## 📝 Postman Collection

Complete API testing guide available in: `backend/POSTMAN_GUIDE.md`

**Key Features:**
- Pre-configured endpoints
- Environment variables for easy testing
- Authentication flow examples
- Common use cases

## 🔄 Workflow Example

```
1. User registers/logs in
   └─> Receives JWT token

2. User creates a room
   └─> Gets invite code

3. Friends join room using invite code
   └─> All become room members

4. Users search for movies
   └─> Results from TMDB

5. Users add movies to room
   └─> Visible to all members

6. Members watch and review movies
   └─> Ratings and comments saved

7. View room insights
   └─> Statistics about movies & reviews
```

## 🤝 Contributing

1. Create a feature branch: `git checkout -b feature/amazing-feature`
2. Commit changes: `git commit -m 'Add amazing feature'`
3. Push to branch: `git push origin feature/amazing-feature`
4. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see LICENSE file for details.

## 💬 Support

For issues, questions, or suggestions:
- Create an issue in the repository
- Check existing issues for solutions
- Review API documentation at `/docs`

## 🎯 Roadmap

- [ ] Real-time notifications (WebSocket)
- [ ] Friend list and recommendations
- [ ] Advanced filtering and sorting
- [ ] Movie watchlist sharing
- [ ] Group viewing sessions
- [ ] Social feed
- [ ] Frontend application

---

**Happy movie watching! 🍿🎬**