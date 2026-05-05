import os
import json
import requests
from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

# Load environment variables from .env file
load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
YOUTUBE_CHANNEL_ID = os.environ.get("YOUTUBE_CHANNEL_ID")

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
CREDS_FILE = "token.json"
CLIENT_SECRET_FILE = "client_secret_280205252247-0jp8c1qp97i56eaejd6uj870du3197un.apps.googleusercontent.com.json"


def get_youtube_service():
    creds = None
    if os.path.exists(CREDS_FILE):
        with open(CREDS_FILE, "r") as f:
            creds_data = json.load(f)
        creds = Credentials.from_authorized_user_info(creds_data, SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(CREDS_FILE, "w") as f:
                f.write(creds.to_json())
        print("[*] Existing token loaded and refreshed if needed!")
    else:
        flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
        creds = flow.run_local_server(port=0)
        with open(CREDS_FILE, "w") as f:
            f.write(creds.to_json())
        print("[+] Token saved! First-time auth complete.")
    return build("youtube", "v3", credentials=creds)


def generate_ai_reply(comment_text):
    if not GEMINI_API_KEY or GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        return "[Please set GEMINI_API_KEY to use AI] Thank you for the comment!"

    try:
        # Optimized to use gemini-2.5-flash for fastest inference
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        headers = {'Content-Type': 'application/json'}

        system_instruction_text = (
            "You are a professional and friendly human YouTuber replying to a viewer's comment on your video. " 
            "Rules to follow strictly:\n"
            "1. Be human-like and professional.\n"
            "2. Never mention or hint that you are an AI or a bot.\n"
            "3. Mirror the length of the viewer's comment (if they write a short comment, write a short reply).\n"
            "4. Prefer concise, 1-line replies whenever possible.\n"
            "5. Do not engage in self-replies."
        )

        data = {
            "system_instruction": {
                "parts": [{"text": system_instruction_text}]
            },
            "contents": [{
                "parts": [{"text": f"Viewer Comment: '{comment_text}'"}]
            }]
        }

        response = requests.post(url, headers=headers, json=data)
        if response.status_code == 429:
             print("[-] Rate limited by Gemini API.")
             return "Thanks for watching!"
             
        response.raise_for_status()

        result = response.json()
        ai_text = result["candidates"][0]["content"]["parts"][0]["text"]
        return ai_text.strip()
    except Exception as e:
        print(f"[-] Error generating AI reply: {e}")
        return "Thank you for the comment!" # Fallback


def process_single_comment(youtube, item, channel_id):
    top_comment = item["snippet"]["topLevelComment"]["snippet"]
    comment_id = item["snippet"]["topLevelComment"]["id"]
    author = top_comment["authorDisplayName"]
    text = top_comment["textOriginal"]

    # Skip our own comments
    if top_comment.get("authorChannelId", {}).get("value") == channel_id:
        return

    print(f"\n[{author}]: {text}")

    # Check if it has replies to avoid spamming the same comment
    if item["snippet"]["totalReplyCount"] == 0:
        print(f"[{author}] -> No replies yet. Generating AI reply...")

        ai_reply = generate_ai_reply(text)
        print(f"[{author}] -> AI Generated Reply: {ai_reply}")

        try:
            youtube.comments().insert(
                part="snippet",
                body={
                    "snippet": {
                        "parentId": comment_id,
                        "textOriginal": ai_reply
                    }
                }
            ).execute()
            print(f"[+] [{author}] -> Reply sent successfully!")
        except Exception as e:
            print(f"[-] [{author}] -> Failed to send reply: {e}")

    else:
        print(f"[*] [{author}] -> This comment already has replies.")


def check_and_reply_comments(youtube, channel_id):
    print("\n[*] Fetching recent comments...")
    request = youtube.commentThreads().list(
        part="snippet,replies",
        allThreadsRelatedToChannelId=channel_id,
        maxResults=20
    )

    try:
        response = request.execute()
    except Exception as e:
        print(f"[-] Error fetching comments: {e}")
        return

    items = response.get("items", [])

    if not items:
         print("[-] No comments found on the channel.")
         return

    # Process comments sequentially to prevent SSL threading errors
    # (googleapiclient is not thread-safe)
    for item in items:
        process_single_comment(youtube, item, channel_id)
    print("\n[+] Comment checking cycle complete.")


if __name__ == "__main__":
    print("========================================")
    print("      YouTube Auto-Reply Bot AI         ")
    print("========================================")
    
    youtube = get_youtube_service()

    # 1. Fetch channel details from .env
    my_channel_id = YOUTUBE_CHANNEL_ID

    if not my_channel_id:
        print("[-] Error: YOUTUBE_CHANNEL_ID is not set in the .env file!")
        print("[!] Please add your channel ID to the .env file to continue.")
        exit(1)

    print(f"[+] Connected using Channel ID from .env: {my_channel_id}")
    print("-" * 30)

    # 2. Fetch and (optionally) reply to comments
    check_and_reply_comments(youtube, my_channel_id)