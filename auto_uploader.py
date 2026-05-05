import os
import time
import subprocess
import shutil
import schedule
import glob
import json
import tempfile
import imageio_ffmpeg
from google import genai
from google.genai import types
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configuration
YOUTUBE_UPLOAD_BIN = r"youtube-upload\bin\youtube-upload"
CLIENT_SECRETS = r"client_secret_280205252247-0jp8c1qp97i56eaejd6uj870du3197un.apps.googleusercontent.com.json"
PENDING_FOLDER = "videos_to_upload"
COMPLETED_FOLDER = "uploaded_videos"

# Make sure folders exist
os.makedirs(PENDING_FOLDER, exist_ok=True)
os.makedirs(COMPLETED_FOLDER, exist_ok=True)

def compress_video_for_gemini(input_path):
    print("[*] Compressing video for faster Gemini processing...")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    
    # Create a temporary file for the compressed video
    temp_dir = tempfile.gettempdir()
    output_filename = "gemini_compressed_" + os.path.basename(input_path)
    output_path = os.path.join(temp_dir, output_filename)
    
    # Compress aggressively: 240p resolution, low bitrate, fast preset
    cmd = [
        ffmpeg_exe, "-y", "-i", input_path,
        "-vf", "scale=-2:240",
        "-c:v", "libx264", "-crf", "35", "-preset", "ultrafast",
        "-c:a", "aac", "-b:a", "32k",
        output_path
    ]
    
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, check=True)
        original_size = os.path.getsize(input_path) / (1024 * 1024)
        compressed_size = os.path.getsize(output_path) / (1024 * 1024)
        print(f"[+] Compression done! {original_size:.2f}MB -> {compressed_size:.2f}MB")
        return output_path
    except Exception as e:
        print(f"[-] Compression failed: {e}. Using original file.")
        return input_path

def get_video_metadata_from_gemini(original_video_path):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("[-] GEMINI_API_KEY environment variable is not set. AI title generation disabled.")
        return None, None, None
        
    # Compress before uploading to Gemini
    compressed_video_path = compress_video_for_gemini(original_video_path)
    
    print(f"\n[*] Uploading {os.path.basename(compressed_video_path)} to Gemini for analysis...")
    client = genai.Client(api_key=api_key)
    
    try:
        # Optimal Upload using SDK
        uploaded_file = client.files.upload(file=compressed_video_path)
        
        print("[*] Waiting for Gemini video processing...")
        while uploaded_file.state.name == "PROCESSING":
            print(".", end="", flush=True)
            time.sleep(2)  # Faster polling for optimal time complexity
            uploaded_file = client.files.get(name=uploaded_file.name)
            
        if uploaded_file.state.name == "FAILED":
            print("\n[-] Video processing failed.")
            if compressed_video_path != original_video_path and os.path.exists(compressed_video_path):
                os.remove(compressed_video_path)
            return None, None, None
            
        print("\n[+] Video processed successfully.")
        print("[*] Generating Title, Description, and Tags...")
        
        prompt = """Analyze this video and provide a catchy YouTube title, an engaging description, and relevant tags.
Return the result strictly as a JSON object with the following format:
{
    "title": "Your Catchy Title",
    "description": "Your engaging description here...",
    "tags": "tag1, tag2, tag3"
}"""

        contents = [uploaded_file, prompt]
        
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        
        # Cleanup temporary compressed file
        if compressed_video_path != original_video_path and os.path.exists(compressed_video_path):
            os.remove(compressed_video_path)
            
        result = json.loads(response.text.strip())
        return result.get("title"), result.get("description"), result.get("tags")
        
    except Exception as e:
        print(f"[-] Gemini Error: {e}")
        # Cleanup temporary compressed file
        if compressed_video_path != original_video_path and os.path.exists(compressed_video_path):
            os.remove(compressed_video_path)
        return None, None, None

def upload_video(video_path):
    video_filename = os.path.basename(video_path)
    base_title, _ = os.path.splitext(video_filename)
    
    title = base_title
    description = f"Auto-uploaded video: {base_title}"
    tags = "auto,upload,python,gemini,ai"
    
    # Try to get AI metadata
    ai_title, ai_desc, ai_tags = get_video_metadata_from_gemini(video_path)
    if ai_title and ai_desc:
        title = ai_title
        description = ai_desc
        if ai_tags:
            tags = ai_tags
        print(f"\n[+] AI Generated Title: {title}")
        print(f"[+] AI Generated Description:\n{description}")
        print(f"[+] AI Generated Tags: {tags}\n")
    else:
        print("\n[!] Using default Title, Description, and Tags.")
    
    print(f"\n[+] Starting YouTube upload for: {video_filename}")
    
    command = [
        "python", YOUTUBE_UPLOAD_BIN,
        "--title", title,
        "--description", description,
        "--category", "Entertainment",
        "--tags", tags,
        "--client-secrets", CLIENT_SECRETS,
        video_path
    ]
    
    try:
        # Run the command and wait for it to finish
        subprocess.run(command, check=True, text=True)
        print(f"[+] Successfully uploaded {video_filename}")
        
        # Move to completed folder
        dest_path = os.path.join(COMPLETED_FOLDER, video_filename)
        shutil.move(video_path, dest_path)
        print(f"[+] Moved {video_filename} to {COMPLETED_FOLDER}/\n")
        
    except subprocess.CalledProcessError as e:
        print(f"[-] Failed to upload {video_filename}. Error: {e}\n")
    except Exception as e:
        print(f"[-] Unexpected error: {e}\n")

def check_and_upload():
    print("[*] Checking for new videos to upload...")
    # Find all mp4 files in the pending folder
    videos = glob.glob(os.path.join(PENDING_FOLDER, "*.mp4"))
    
    if not videos:
        print("[-] No new videos found.")
        return
    
    for video in videos:
        upload_video(video)

def run_bot_tasks():
    print("\n" + "="*40)
    print("   Running Scheduled YT Tasks")
    print("="*40)
    
    # 1. Check and upload videos
    check_and_upload()
    
    # 2. Check and reply to comments
    try:
        from auto_yt_reply import get_youtube_service, check_and_reply_comments
        my_channel_id = os.environ.get("YOUTUBE_CHANNEL_ID")
        if my_channel_id:
            print("\n[*] Starting Comment Auto-Reply check...")
            youtube = get_youtube_service()
            check_and_reply_comments(youtube, my_channel_id)
        else:
            print("\n[-] Skipping comments: YOUTUBE_CHANNEL_ID not set in .env")
    except Exception as e:
        print(f"\n[-] Error running comment bot: {e}")

if __name__ == "__main__":
    print("========================================")
    print("   YouTube Auto-Uploader + Reply Bot    ")
    print("========================================")
    print(f"Drop your .mp4 files into the '{PENDING_FOLDER}' folder.")
    
    # Run once immediately on start
    run_bot_tasks()
    
    # Schedule to run every hour
    schedule.every(1).hours.do(run_bot_tasks)
    
    print("\n[*] Scheduler is active. Press Ctrl+C to stop.")
    while True:
        schedule.run_pending()
        time.sleep(60)
