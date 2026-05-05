# YouTube Auto-Uploader & Reply Bot AI

This project automates the process of uploading videos to YouTube and replying to comments using Google's Gemini AI.

## Features

1. **Auto Video Uploading (`auto_uploader.py`)**:
   - Monitors a `videos_to_upload/` folder for new `.mp4` files.
   - Automatically compresses the video and uses **Gemini AI (gemini-2.5-flash)** to generate an engaging YouTube title, description, and tags.
   - Uploads the video to YouTube using the `youtube-upload` library.
   - Moves successfully uploaded videos to the `uploaded_videos/` folder.

2. **Auto Comment Reply (`auto_yt_reply.py`)**:
   - Fetches recent comments from your YouTube channel.
   - Uses **Gemini AI** to read comments and generate professional, human-like replies without hinting it's a bot.
   - Automatically replies to comments that haven't been replied to yet.

## Setup

1. **Install Dependencies**:
   Ensure you have all the required Python libraries.
   ```bash
   pip install google-genai python-dotenv google-api-python-client google-auth-httplib2 google-auth-oauthlib requests imageio-ffmpeg schedule
   ```

2. **Environment Variables**:
   Create a `.env` file in the root directory with the following variables:
   ```env
   GEMINI_API_KEY=your_gemini_api_key
   YOUTUBE_CHANNEL_ID=your_youtube_channel_id
   ```

3. **YouTube API Configuration**:
   - Place your `client_secret_*.json` file in the root directory. This is obtained from the Google Cloud Console for the YouTube Data API v3.
   - On the first run, the script will open a browser window to authenticate and create a `token.json` file.

4. **Folders**:
   The script will automatically create these folders if they don't exist:
   - `videos_to_upload/` - Place `.mp4` videos here.
   - `uploaded_videos/` - Videos are moved here after successful upload.

## Usage

Run the main bot script:
```bash
python auto_uploader.py
```
- The script immediately processes any videos in `videos_to_upload/` and checks for new comments.
- It will then continue to run and schedule these tasks to execute every 1 hour.
