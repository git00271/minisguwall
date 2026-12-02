import os
import re
import json
import requests
import sys
import subprocess
import base64
import uuid
import shutil
import time
from PIL import Image
from io import BytesIO
from bs4 import BeautifulSoup
from deep_translator import GoogleTranslator, MyMemoryTranslator

# Reconfigure stdout to use UTF-8 to prevent encoding errors on Windows when printing emojis
sys.stdout.reconfigure(encoding='utf-8')

# Target languages mapping for deep-translator
LANG_MAP = {
    "en": "en",
    "ja": "ja",
    "ru": "ru",
    "ar": "ar",
    "zh": "zh-CN"
}

SHORTCODE_RE = re.compile(r"^[A-Za-z0-9_-]{5,32}$")
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_VIDEO_BYTES = 60 * 1024 * 1024

def is_safe_shortcode(shortcode):
    return bool(shortcode and SHORTCODE_RE.match(shortcode))

def extract_shortcode(url):
    if not url:
        return ""
    url = url.split("?")[0].rstrip('/')
    parts = url.split('/')
    if len(parts) >= 1:
        candidate = parts[-1]
        return candidate if is_safe_shortcode(candidate) else ""
    return ""

def shortcode_to_id(shortcode):
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
    media_id = 0
    for char in shortcode:
        try:
            media_id = (media_id * 64) + alphabet.index(char)
        except ValueError:
            return 0
    return media_id

def id_to_shortcode(media_id):
    media_id = int(str(media_id).split('_')[0])
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
    shortcode = ''
    while media_id > 0:
        media_id, remainder = divmod(media_id, 64)
        shortcode = alphabet[remainder] + shortcode
    return shortcode

EVENT_EXCLUDE_KEYWORDS = [
    "이벤트", "event", "e음카드", "이음카드", "피해지원금", "지원금", 
    "캐시백", "고유가", "생일자", "초성", "럭키박스", "할인행사", 
    "special event", "수능", "혜택", "캐쉬백", "사용처", "공지사항", "안내문"
]

def is_non_piercing_event_post(caption):
    if not caption:
        return False
    caption_lower = caption.lower()
    return any(kw in caption_lower for kw in EVENT_EXCLUDE_KEYWORDS)

def classify_category(caption):
    if not caption:
        return "ear"
    caption_lower = caption.lower()
    
    body_keywords = ["배꼽", "바디피어싱", "바디 피어싱", "쇄골", "더멀", "dermal", "belly", "navel", "collarbone", "대이비스", "플랫서페이스", "플렛서페이스", "서페이스", "surface", "손가락", "finger", "가슴피어싱", "chest", "목피어싱", "뒷목", "neck piercing", "손목", "wrist"]
    face_keywords = ["입술", "셉텀", "눈썹", "코피어싱", "콧볼", "콧망울", "보조개", "lip piercing", "septum", "eyebrow", "nose piercing", "nostril", "dahlia", "medusa", "달리아", "메두사", "딩플", "셉텀피어싱", "눈썹피어싱", "피어싱코", "입술피어싱", "피어싱입술", "보조개피어싱", "혀피어싱", "tongue piercing", "딤플", "dimple"]
    
    if any(k in caption_lower for k in body_keywords):
        return "body"
    elif any(k in caption_lower for k in face_keywords):
        return "face"
    return "ear"

MYMEMORY_LANG_MAP = {
    "en": "en-US",
    "ja": "ja-JP",
    "ru": "ru-RU",
    "ar": "ar-SA",
    "zh": "zh-CN"
}
HANGUL_RE = re.compile(r"[가-힣]")

def _get_gemini_api_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    local_env = os.path.join("..", "AIChat", ".env")
    if os.path.exists(local_env):
        try:
            with open(local_env, "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("GEMINI_API_KEY="):
                        val = line.split("=", 1)[1].strip()
                        if val:
                            return val
        except Exception:
            pass
    return ""

def _translate_via_gemini(text, target_langs):
    api_key = _get_gemini_api_key()
    if not api_key or not text:
        return {}
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    prompt = (
        "Translate the following Korean piercing studio Instagram caption naturally into "
        f"{', '.join(target_langs)}. Preserve emojis, line breaks, store hours/phone, and piercing terminology "
        "(e.g., 귀테리어 -> Ear Curation, 인더스트리얼 -> Industrial, 귓바퀴 -> Helix, 이너컨츠 -> Inner Conch, 배꼽피어싱 -> Navel Piercing). "
        "CRITICAL RULE: Do NOT leave ANY Korean Hangul characters (가-힣) anywhere in the output. "
        "Fully translate or transliterate all Korean place names and hashtags into the target script "
        "(구월동 -> en: Guwol-dong, ja: 九月洞, ru: Гувольдон, ar: غوول دونغ, zh: 九月洞). "
        "Return ONLY valid JSON with keys " + json.dumps(target_langs) + ".\n\nCaption:\n" + text
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.15}
    }
    try:
        res = requests.post(url, params={"key": api_key}, json=payload, timeout=30)
        if res.status_code == 200:
            raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return {k: str(parsed[k]).strip() for k in target_langs if parsed.get(k)}
    except Exception as e:
        print(f" -> Gemini translation fallback triggered: {type(e).__name__}")
    return {}

def _split_long_segment(segment, max_len=420):
    if len(segment) <= max_len:
        return [segment]
    parts = []
    remaining = segment
    while len(remaining) > max_len:
        split_at = remaining.rfind(" ", 0, max_len)
        if split_at <= 0:
            split_at = max_len
        parts.append(remaining[:split_at])
        remaining = remaining[split_at:].lstrip(" ")
    if remaining:
        parts.append(remaining)
    return parts

def _translate_chunked_mymemory(text, lang_code):
    target_mm = MYMEMORY_LANG_MAP[lang_code]
    chunks = []
    cur = ""
    for line in text.splitlines(keepends=True):
        for seg in _split_long_segment(line, 420):
            if len(cur) + len(seg) > 420 and cur:
                chunks.append(cur)
                cur = seg
            else:
                cur += seg
    if cur:
        chunks.append(cur)
    out = []
    for ch in chunks:
        if not ch.strip():
            out.append(ch)
            continue
        res = MyMemoryTranslator(source="ko-KR", target=target_mm).translate(ch)
        out.append(res or ch)
        time.sleep(0.35)
    return "".join(out)

def _needs_translation(ko_text, translated_text):
    if not ko_text or not HANGUL_RE.search(ko_text):
        return False
    if not translated_text or not translated_text.strip():
        return True
    if translated_text.strip() == ko_text.strip():
        return True
    # Also flag partial translations that leaked Korean Hangul syllables
    return bool(HANGUL_RE.search(translated_text))

def translate_caption(text, existing=None):
    translations = dict(existing) if isinstance(existing, dict) else {}
    translations["ko"] = text or ""
    if not text:
        for lang in LANG_MAP.keys():
            translations[lang] = ""
        return translations

    missing_langs = [lang for lang in LANG_MAP.keys() if _needs_translation(text, translations.get(lang, ""))]
    if not missing_langs:
        return translations

    print(f"Translating caption ({','.join(missing_langs)}): {text[:30]}...")

    # Tier 1: Gemini JSON batch translation (1 call for all 5 languages, high quality)
    gemini_out = _translate_via_gemini(text, missing_langs)
    for lang_code, val in gemini_out.items():
        if val and not _needs_translation(text, val):
            translations[lang_code] = val
            print(f" -> Translated to {lang_code} via Gemini.")

    # Tier 2 & 3: Paced GoogleTranslator -> MyMemoryTranslator fallback for any remaining languages
    remaining = [lang for lang in missing_langs if _needs_translation(text, translations.get(lang, ""))]
    for lang_code in remaining:
        translator_code = LANG_MAP[lang_code]
        translated = ""
        try:
            time.sleep(0.8)
            translated = GoogleTranslator(source='ko', target=translator_code).translate(text)
            if translated and not _needs_translation(text, translated):
                translations[lang_code] = translated
                print(f" -> Translated to {lang_code} via GoogleTranslator.")
                continue
        except Exception as e:
            print(f" -> GoogleTranslator failed for {lang_code}: {type(e).__name__}")

        try:
            translated = _translate_chunked_mymemory(text, lang_code)
            if translated and not _needs_translation(text, translated):
                translations[lang_code] = translated
                print(f" -> Translated to {lang_code} via MyMemoryTranslator.")
                continue
        except Exception as e:
            print(f" -> MyMemoryTranslator failed for {lang_code}: {type(e).__name__}")

        translations.setdefault(lang_code, text)

    return translations

def download_and_optimize_video(video_url, shortcode, headers):
    if not video_url or not is_safe_shortcode(shortcode):
        return None
    videos_dir = "videos"
    os.makedirs(videos_dir, exist_ok=True)
    out_path = os.path.join(videos_dir, f"sync_{shortcode}.mp4")
    tmp_path = os.path.join(videos_dir, f"sync_{shortcode}.tmp.mp4")

    try:
        vid_res = requests.get(video_url, headers=headers, stream=True, timeout=60)
        if vid_res.status_code != 200:
            print(f"Failed to download video for {shortcode}. Status code: {vid_res.status_code}")
            return None
        downloaded = 0
        with open(tmp_path, "wb") as f:
            for chunk in vid_res.iter_content(chunk_size=1024 * 256):
                if chunk:
                    downloaded += len(chunk)
                    if downloaded > MAX_VIDEO_BYTES:
                        raise ValueError("Video exceeds maximum allowed download size (60 MB)")
                    f.write(chunk)

        if shutil.which("ffmpeg"):
            cmd = [
                "ffmpeg", "-y", "-i", tmp_path,
                "-vf", "scale='min(720,iw)':-2",
                "-c:v", "libx264", "-profile:v", "main", "-pix_fmt", "yuv420p",
                "-crf", "28", "-preset", "fast",
                "-movflags", "+faststart",
                "-c:a", "aac", "-b:a", "96k",
                out_path
            ]
            result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if result.returncode == 0 and os.path.exists(out_path):
                os.remove(tmp_path)
                size_mb = os.path.getsize(out_path) / (1024 * 1024)
                print(f"Downloaded and compressed video to {out_path} ({size_mb:.2f} MB)")
                return f"videos/sync_{shortcode}.mp4"
            else:
                print(f"Warning: ffmpeg compression failed for {shortcode}, using raw mp4.")
                os.replace(tmp_path, out_path)
                return f"videos/sync_{shortcode}.mp4"
        else:
            os.replace(tmp_path, out_path)
            size_mb = os.path.getsize(out_path) / (1024 * 1024)
            print(f"Downloaded raw video to {out_path} ({size_mb:.2f} MB)")
            return f"videos/sync_{shortcode}.mp4"
    except Exception as e:
        print(f"Error downloading video for {shortcode}: {e}")
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        return None

def main():
    synced_json_path = os.path.join("images", "instagram_synced.json")
    
    # Load already synced posts
    if os.path.exists(synced_json_path):
        with open(synced_json_path, "r", encoding="utf-8") as f:
            try:
                synced_posts = json.load(f)
            except Exception:
                synced_posts = []
    else:
        synced_posts = []
        
    synced_ids = {post["id"] for post in synced_posts}
    
    # Also load curated posts from translate_data.py to extract shortcodes (prevent duplicates)
    curated_shortcodes = set()
    try:
        with open("translate_data.py", "r", encoding="utf-8") as f:
            for line in f:
                if '"link":' in line:
                    start_idx = line.find('"link":') + 8
                    end_idx = line.find('"', start_idx)
                    link_url = line[start_idx:end_idx]
                    shortcode = extract_shortcode(link_url)
                    if shortcode:
                        curated_shortcodes.add(shortcode)
    except Exception as e:
        print(f"Warning: Could not parse translate_data.py for curated links: {e}")
    # 1. Primary API: Meta Graph API (Official)
    parsed_items = []
    success_api = False
    
    token = os.environ.get("INSTAGRAM_PAGE_ACCESS_TOKEN", "").strip()
    if not token:
        local_env_path = os.path.join("..", "AIChat", ".env")
        if os.path.exists(local_env_path):
            try:
                with open(local_env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.startswith("INSTAGRAM_PAGE_ACCESS_TOKEN="):
                            token = line.split("=", 1)[1].strip()
                            if token:
                                print("Loaded Meta Graph API Token from local .env")
                                break
            except Exception as e:
                print(f"Warning: Could not read local .env token: {type(e).__name__}")

    if token:
        try:
            print("Fetching posts from Meta Graph API...")
            graph_url = "https://graph.facebook.com/v19.0/me"
            graph_params = {
                "fields": "instagram_business_account{media.limit(50){id,caption,media_type,media_url,permalink,thumbnail_url,timestamp}}"
            }
            graph_headers = {"Authorization": f"Bearer {token}"}
            graph_res = requests.get(graph_url, params=graph_params, headers=graph_headers, timeout=20)
            if graph_res.status_code == 200:
                media_list = graph_res.json().get('instagram_business_account', {}).get('media', {}).get('data', [])
                print(f"Successfully retrieved {len(media_list)} items from Meta Graph API.")
                for item in media_list:
                    permalink = item.get("permalink", "")
                    shortcode = extract_shortcode(permalink)
                    if not shortcode:
                        continue
                    
                    media_type = item.get("media_type", "IMAGE")
                    video_url = None
                    if media_type == "VIDEO":
                        img_url = item.get("thumbnail_url") or item.get("media_url")
                        video_url = item.get("media_url")
                    else:
                        img_url = item.get("media_url") or item.get("thumbnail_url")
                    if not img_url:
                        continue
                        
                    caption = item.get("caption", "")
                    media_id = shortcode_to_id(shortcode)
                    
                    parsed_items.append({
                        "shortcode": shortcode,
                        "media_id": media_id,
                        "media_type": media_type,
                        "img_url": img_url,
                        "video_url": video_url,
                        "caption": caption,
                        "timestamp": item.get("timestamp")
                    })
                success_api = True
            else:
                print(f"Warning: Meta Graph API failed with status {graph_res.status_code}")
        except Exception as e:
            print(f"Warning: Meta Graph API exception: {type(e).__name__}")

    # Fallback 1: storynavigation.com
    if not success_api:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept-Language': 'ko,en-US;q=0.9,en;q=0.8'
        }
        
        try:
            print("Falling back to storynavigation.com API...")
            session = requests.Session()
            profile_url = "https://storynavigation.com/user/guwall.minis"
            
            # Load user page to establish session and extract CSRF token
            page_res = session.get(profile_url, headers=headers, timeout=15)
            if page_res.status_code == 200:
                soup = BeautifulSoup(page_res.text, 'html.parser')
                csrf_tag = soup.find('meta', {'name': 'csrf-token'})
                if csrf_tag:
                    csrf_token = csrf_tag.get('content')
                    
                    # Fetch medias JSON using the extracted CSRF token
                    medias_url = "https://storynavigation.com/get-user-medias"
                    medias_headers = {
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                        'Accept': 'application/json, text/plain, */*',
                        'Content-Type': 'application/json;charset=UTF-8',
                        'X-CSRF-TOKEN': csrf_token,
                        'Referer': profile_url
                    }
                    payload = {"user_name": "guwall.minis"}
                    post_res = session.post(medias_url, json=payload, headers=medias_headers, timeout=15)
                    
                    if post_res.status_code == 200:
                        medias_data = post_res.json()
                        if isinstance(medias_data, list):
                            print(f"Successfully retrieved {len(medias_data)} items from storynavigation.")
                            for post in medias_data:
                                shortcode = post.get("id") # E.g., DbFqKBvhz3L
                                if not shortcode:
                                    continue
                                
                                b64_url = post.get("thumbnailUrl")
                                if not b64_url:
                                    continue
                                    
                                try:
                                    img_url = base64.b64decode(b64_url).decode('utf-8')
                                except Exception:
                                    continue
                                    
                                caption = post.get("caption", "")
                                media_id = shortcode_to_id(shortcode)
                                
                                parsed_items.append({
                                    "shortcode": shortcode,
                                    "media_id": media_id,
                                    "img_url": img_url,
                                    "caption": caption
                                })
                            success_api = True
        except Exception as e:
            print(f"Warning: Failed to fetch from storynavigation API: {e}")

    # Fallback 2: insta-story.com
    if not success_api:
        print("Falling back to insta-story.com API...")
        url = "https://insta-story.com/api/v1/web/profile"
        visitor_id = str(uuid.uuid4())
        payload = {
            "username": "guwall.minis",
            "visitor_id": visitor_id
        }
        fallback_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Content-Type': 'application/json',
            'Accept': 'application/json, text/plain, */*'
        }
        
        try:
            res = requests.post(url, json=payload, headers=fallback_headers, timeout=15)
            if res.status_code == 200:
                data = res.json()
                posts = data.get("posts") or []
                print(f"Found {len(posts)} items on fallback API.")
                for post in posts:
                    media_id_str = post.get("id")
                    if not media_id_str:
                        continue
                    media_id = int(media_id_str.split('_')[0])
                    shortcode = id_to_shortcode(media_id)
                    source_b64 = post.get("source")
                    if not source_b64:
                        continue
                    try:
                        img_url = base64.b64decode(source_b64).decode('utf-8')
                    except Exception:
                        continue
                        
                    parsed_items.append({
                        "shortcode": shortcode,
                        "media_id": media_id,
                        "img_url": img_url,
                        "caption": "" # No captions available on fallback API
                    })
            else:
                print(f"Fallback API failed with status: {res.status_code}")
        except Exception as e:
            print(f"Error calling fallback API: {e}")
        
    synced_by_id = {post["id"]: post for post in synced_posts}
    
    # Pre-define current timestamp for new posts
    from datetime import datetime, timezone, timedelta
    kst = timezone(timedelta(hours=9))
    current_time_str = datetime.now(kst).strftime("%Y-%m-%dT%H:%M:%S%z")

    new_posts_added = 0
    videos_backfilled = 0

    # Process items in chronological order (oldest first) so they append in correct order in database
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    
    for item in reversed(parsed_items):
        shortcode = item["shortcode"]
        if not is_safe_shortcode(shortcode):
            continue
        post_id = f"sync_{shortcode}"
        permalink = f"https://www.instagram.com/p/{shortcode}/"
        media_type = item.get("media_type", "IMAGE")
        video_url = item.get("video_url")
        
        # Check if already synced — backfill video if missing
        if post_id in synced_by_id:
            existing_post = synced_by_id[post_id]
            if media_type == "VIDEO" and video_url:
                existing_vid = existing_post.get("video")
                if not existing_vid or not os.path.exists(existing_vid):
                    print(f"Backfilling video for existing post {post_id}...")
                    vid_path = download_and_optimize_video(video_url, shortcode, headers)
                    if vid_path:
                        existing_post["media_type"] = "VIDEO"
                        existing_post["video"] = vid_path
                        videos_backfilled += 1
            continue
        if shortcode and shortcode in curated_shortcodes:
            print(f"Skipping post {post_id} (shortcode {shortcode}) as it is already in curated posts.")
            continue

        # Check if non-piercing event / notice post
        caption = item.get("caption") or ""
        if is_non_piercing_event_post(caption):
            print(f"Skipping non-piercing event/notice post {post_id}: {caption[:50]}...")
            continue

        print(f"Processing new post ID: {post_id} ({permalink})")
        
        # Download image (with size cap)
        try:
            img_res = requests.get(item["img_url"], headers=headers, stream=True, timeout=15)
            if img_res.status_code != 200:
                print(f"Failed to download image for {post_id}. Status code: {img_res.status_code}")
                continue
            buf = BytesIO()
            img_bytes = 0
            for chunk in img_res.iter_content(chunk_size=1024 * 64):
                if chunk:
                    img_bytes += len(chunk)
                    if img_bytes > MAX_IMAGE_BYTES:
                        raise ValueError("Image exceeds maximum allowed download size (15 MB)")
                    buf.write(chunk)
            buf.seek(0)
            # Convert to WebP
            img = Image.open(buf)
            webp_path = os.path.join("images", f"sync_{shortcode}.webp")
            img.save(webp_path, "WEBP", quality=75)
            print(f"Downloaded and converted image to {webp_path}")
        except Exception as e:
            print(f"Error processing image for post {post_id}: {e}")
            continue

        # Download video if VIDEO post
        video_path = None
        if media_type == "VIDEO" and video_url:
            video_path = download_and_optimize_video(video_url, shortcode, headers)
            
        # Classify category
        caption = item.get("caption")
        if not caption:
            caption = "#구월동피어싱 #인천피어싱 #피어싱 #미니스피어싱 by @guwall.minis"
        category = classify_category(caption)
        print(f"Classified category: {category}")
        
        # Translate caption
        translations = translate_caption(caption)
        
        # Append to synced database (preserve real Instagram publication timestamp when available)
        pub_timestamp = item.get("timestamp") or current_time_str
        new_post = {
            "id": post_id,
            "category": category,
            "image": f"images/sync_{shortcode}.webp",
            "link": permalink,
            "description": translations,
            "timestamp": pub_timestamp
        }
        if video_path:
            new_post["media_type"] = "VIDEO"
            new_post["video"] = video_path
        synced_posts.append(new_post)
        synced_by_id[post_id] = new_post
        new_posts_added += 1
        
    # Auto-backfill missing/fallback translations across all existing synced posts
    translations_repaired = 0
    for post in synced_posts:
        desc = post.get("description")
        if isinstance(desc, dict):
            ko_text = desc.get("ko", "")
            if any(_needs_translation(ko_text, desc.get(lang, "")) for lang in LANG_MAP.keys()):
                updated_desc = translate_caption(ko_text, existing=desc)
                if updated_desc != desc:
                    post["description"] = updated_desc
                    translations_repaired += 1

    if new_posts_added > 0 or videos_backfilled > 0 or translations_repaired > 0:
        print(f"Added {new_posts_added} new posts, backfilled {videos_backfilled} videos, repaired {translations_repaired} translations.")
        with open(synced_json_path, "w", encoding="utf-8") as f:
            json.dump(synced_posts, f, ensure_ascii=False, indent=2)
            
        # Run translate_data.py to rebuild
        print("Running translate_data.py to rebuild posts_data.js...")
        subprocess.run(["python", "translate_data.py"], check=True)
    else:
        print("No new posts, videos, or missing translations found.")

if __name__ == "__main__":
    main()
