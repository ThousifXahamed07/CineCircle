# CineCircle API - Postman Collection Guide

## 📦 Import Instructions

### Step 1: Open Postman
- Open Postman application on your computer
- If you don't have Postman, download it from [postman.com](https://www.postman.com/)

### Step 2: Import Collection
1. Click on **File** → **Import**
2. Select **Upload Files**
3. Navigate to `/Users/thousifahamed/Desktop/CineCircle/CineCircle_API.postman_collection.json`
4. Click **Open** and then **Import**

### Step 3: Configure Environment Variables
The collection uses the following variables that you should update:

- **base_url**: `http://127.0.0.1:8000` (Your backend URL)
- **access_token**: Get this after logging in
- **room_id**: ID of the room you're working with
- **movie_id**: ID of the movie you're working with
- **review_id**: ID of the review you're working with

## 🔐 Authentication Flow

### 1. Register a New User
```
POST /api/auth/register
```
**Body:**
```json
{
  "email": "user@example.com",
  "username": "johndoe",
  "password": "securepassword123",
  "avatar_url": "https://example.com/avatar.jpg"
}
```
**Response:** Returns `access_token` - Copy this token!

### 2. Login
```
POST /api/auth/login
```
**Body:**
```json
{
  "email": "user@example.com",
  "password": "securepassword123"
}
```
**Response:** Returns `access_token`

### 3. Save Token to Variable
After getting the token:
1. Copy the `access_token` from the response
2. In Postman, click on the **Variables** tab (bottom area)
3. Paste the token in the `access_token` variable
4. Or click on **Environments** and manage it there

## 🏠 Workflow

### 1. Create a Room
```
POST /api/rooms
```
**Body:**
```json
{
  "name": "Movie Night 2024",
  "cover_emoji": "🎬"
}
```
**Response:** Get `id` from response → Save as `room_id` variable

### 2. Invite Friends
Share the `invite_code` from the room response with your friends

### 3. Friends Join Room
```
POST /api/rooms/join
```
**Body:**
```json
{
  "invite_code": "ABC12345"
}
```

### 4. Search for Movies
```
GET /api/movies/search?q=The+Shawshank+Redemption
```

### 5. Add Movie to Room
```
POST /api/rooms/{{room_id}}/movies
```
**Body:**
```json
{
  "tmdb_id": 278,
  "title": "The Shawshank Redemption",
  "poster_url": "https://image.tmdb.org/t/p/w500/q6725aR8Zs4IwWvF3ia3Q41e5ub.jpg",
  "overview": "Two imprisoned men bond over a number of years..."
}
```
**Response:** Get `id` from response → Save as `movie_id` variable

### 6. Create a Review
```
POST /api/rooms/{{room_id}}/movies/{{movie_id}}/reviews
```
**Body:**
```json
{
  "rating": 5,
  "mood_tags": ["inspiring", "thoughtful"],
  "text": "Amazing movie! A masterpiece of cinema."
}
```

### 7. Update Movie Status
```
PATCH /api/rooms/{{room_id}}/movies/{{movie_id}}/status
```
**Body:**
```json
{
  "status": "watched"
}
```

## 📊 Get Insights
```
GET /api/rooms/{{room_id}}/insights
```
Get statistics about the room's movies and reviews.

```
GET /api/rooms/{{room_id}}/insights/me
```
Get your personal viewing statistics.

## ✅ Health Check
```
GET /health
```
Check if backend is running and database is connected.

## 🚀 Testing Tips

1. **Test in Order**: Use the collection from top to bottom
2. **Copy IDs**: When you get responses, copy important IDs to the variables
3. **Check Status**: Always verify the HTTP status code (200, 201, etc.)
4. **Read Errors**: If something fails, read the error message in the response
5. **Use Pre-request Scripts**: You can add scripts to automatically save IDs to variables

## 📝 Common Status Codes

- **200 OK**: Request successful
- **201 Created**: Resource created successfully
- **400 Bad Request**: Missing or invalid data
- **401 Unauthorized**: Missing or invalid token
- **403 Forbidden**: Not authorized to access this resource
- **404 Not Found**: Resource not found
- **422 Unprocessable Entity**: Invalid request format
- **500 Internal Server Error**: Server error

## 🔗 API Documentation

Once the backend is running, access the interactive API documentation:
- **Swagger UI**: http://127.0.0.1:8000/docs
- **ReDoc**: http://127.0.0.1:8000/redoc

## 🆘 Troubleshooting

### Issue: "Cannot GET /api/..."
- Make sure backend is running: `python -m uvicorn app.main:app --reload`
- Check base_url variable is correct

### Issue: "Unauthorized"
- Make sure you have a valid access_token
- Token might have expired, login again

### Issue: "Not a member of this room"
- Make sure you joined the room before trying to add movies

### Issue: TMDB API errors
- Verify TMDB API key is correct in `.env`
- Check internet connection

## 📧 Need Help?
- Check the error messages in the response
- Review the `.env` file configuration
- Check backend logs in terminal

