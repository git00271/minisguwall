"""
Automated SEO Builder for Minis Piercing Guwol (https://minisguwall.shop)
- Generates 5 static, crawlable Korean SEO landing pages with real synced portfolio photos
- Updates sitemap.xml (all 6 canonical URLs + fresh KST lastmod)
- Updates rss.xml (latest 20 synced Instagram posts with RFC-822 pubDate & image enclosures)
Called automatically from translate_data.py / sync_instagram.py.
"""
import os
import re
import json
import html
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime

SITE_URL = "https://minisguwall.shop"
KST = timezone(timedelta(hours=9))
FA_SRI = "sha512-iecdLmaskl7CVkqkXNQ/ZH/XLlvWZOJyj7Yy7tcenmpD1ypASozpmT/E0iPtmFIB46ZmdtAc9eNBvH0H/ZpiBw=="
CSP_META = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
    "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com data:; "
    "img-src 'self' data: blob: https:; "
    "media-src 'self' blob: https:; "
    "connect-src 'self' https://161.33.208.191.sslip.io http://127.0.0.1:8000 http://localhost:8000; "
    "object-src 'none'; base-uri 'self'; form-action 'self';"
)

SEO_PAGES = [
    {
        "filename": "ear-piercing.html",
        "path": "/ear-piercing.html",
        "category": "ear",
        "nav_label": "귀피어싱·귀테리어",
        "title": "구월동 귀피어싱 · 귀테리어 전문 | 귓바퀴·이너컨츠·트라거스·사선 | 미니스 피어싱 구월점",
        "description": "인천 구월동 로데오거리 미니스 피어싱 구월점의 맞춤 귀테리어 가이드. 귓볼, 귓바퀴(헬릭스), 이너컨츠, 아웃컨츠, 트라거스, 룩, 사선(인더스트리얼) 부위별 통증·회복기간과 실제 시술 포트폴리오를 확인하세요.",
        "keywords": "구월동 귀피어싱, 인천 귀테리어, 구월동 귀뚫는곳, 구월동 귓바퀴 피어싱, 구월동 이너컨츠, 구월동 트라거스, 인천 사선피어싱, 인더스트리얼 피어싱, 미니스 피어싱 구월점",
        "h1": "구월동 귀피어싱 &amp; 맞춤 귀테리어 가이드",
        "badge": "EAR CURATION &amp; PIERCING",
        "intro": "인천 구월동 로데오거리(큰 올리브영 맞은편) <strong>미니스 피어싱 구월점</strong>에서는 고객님의 귀 연골 형태와 페이스 라인을 정밀하게 진단하여, 통증은 최소화하고 밸런스는 극대화하는 1:1 맞춤 귀테리어를 제안합니다. 모든 시술은 <strong>1회용 멸균 바늘</strong>과 UV·알코올 이중 소독 시스템으로 안전하게 진행됩니다.",
        "table_title": "인기 귀 피어싱 부위별 회복 기간 &amp; 통증 지수",
        "table_rows": [
            ("귓볼 (Lobe)", "4 ~ 6주", "★☆☆☆☆ (1/5)", "피어싱 입문자 추천, 멀티 귓볼·링·스터드 자유 연출"),
            ("귓바퀴 (Helix)", "2 ~ 3개월", "★★☆☆☆ (2/5)", "정면 노출도가 높은 귀테리어 핵심 포인트 부위"),
            ("이너컨츠 (Inner Conch)", "2 ~ 3개월", "★★★☆☆ (3/5)", "입체감 있는 반짝임, 링·볼드 주얼리 세팅 인기 1위"),
            ("아웃컨츠 / 플랫 (Flat)", "2 ~ 3개월", "★★★☆☆ (3/5)", "넓은 연골 캔버스로 파츠·클러스터·리본 포인트 최적"),
            ("트라거스 (Tragus)", "2 ~ 3개월", "★★★☆☆ (3/5)", "얼굴형을 밝혀주는 데일리 라블렛(납작한 뒷면) 추천"),
            ("룩 (Rook)", "3 ~ 4개월", "★★★★☆ (4/5)", "안쪽 접힌 연골 세로 시술, 바나나바벨·미니링 포인트"),
            ("사선 / 인더스트리얼", "3 ~ 4개월", "★★★★☆ (4/5)", "두 구멍을 하나의 바벨로 연결하는 시그니처 스트릿 룩"),
        ],
        "tips_title": "미니스 구월점 귀테리어만의 차별점",
        "tips": [
            "<strong>얼굴형·귀 라인 1:1 마킹 상담</strong>: 시술 전 거울을 보며 각도와 간격을 함께 확인한 뒤 시술합니다.",
            "<strong>14K 골드 · 티타늄 · 써지컬 스틸 완비</strong>: 알레르기 민감 피부도 안심할 수 있는 정품 소재만 취급합니다.",
            "<strong>당일 바길이·라블렛·스톤 맞춤 세팅</strong>: 붓기를 고려한 초기 바길이 설정 및 회복 후 짧은 바 교체 지원.",
        ],
        "service_name": "인천 구월동 귀피어싱 및 맞춤 귀테리어 시술",
    },
    {
        "filename": "body-piercing.html",
        "path": "/body-piercing.html",
        "category": "body",
        "nav_label": "배꼽·바디피어싱",
        "title": "인천 구월동 배꼽피어싱 · 더멀 · 바디피어싱 전문 | 미니스 피어싱 구월점",
        "description": "인천 구월동 로데오거리 배꼽피어싱·더멀·쇄골·서페이스 바디피어싱 전문샵 미니스 피어싱 구월점. 체형에 맞춘 자연스러운 각도, 1회용 멸균 바늘, 알레르기 방지 소재로 안전하게 시술합니다.",
        "keywords": "구월동 배꼽피어싱, 인천 배꼽피어싱, 인천 바디피어싱, 구월동 더멀피어싱, 쇄골 피어싱, 서페이스 피어싱, 배꼽 피어싱 관리, 미니스 피어싱 구월점",
        "h1": "인천 구월동 배꼽피어싱 &amp; 바디피어싱 전문",
        "badge": "BODY &amp; NAVEL PIERCING",
        "intro": "크롭티와 바캉스 룩의 완성, <strong>배꼽피어싱</strong>부터 시선을 사로잡는 <strong>마이크로 더멀·쇄골·서페이스</strong>까지. <strong>미니스 피어싱 구월점</strong>은 체형과 피부 두께, 움직임 라인을 고려해 밀림(리젝션) 위험을 낮추고 오랫동안 예쁘게 유지되는 정밀 바디 피어싱을 진행합니다.",
        "table_title": "주요 바디 피어싱 부위별 가이드",
        "table_rows": [
            ("배꼽 피어싱 (Navel)", "3 ~ 6개월", "★★☆☆☆ (2/5)", "배꼽 라인과 체형에 맞춘 깊이·각도 세팅, 바길이 조절"),
            ("마이크로 더멀 (Dermal)", "2 ~ 3개월", "★★★☆☆ (3/5)", "쇄골·눈밑·손목 등 원하는 위치에 보석처럼 반짝이는 포인트"),
            ("쇄골 / 서페이스", "3 ~ 6개월", "★★★☆☆ (3/5)", "피부 텐션을 고려한 전용 서페이스 바벨 적용"),
            ("손가락 / 손목 포인트", "2 ~ 4개월", "★★★☆☆ (3/5)", "생활 패턴 상담 후 걸림이 적은 디자인으로 맞춤 추천"),
        ],
        "tips_title": "배꼽·바디피어싱 시술 전후 핵심 체크리스트",
        "tips": [
            "<strong>편안한 복장으로 방문</strong>: 배꼽피어싱 시술 당일은 하이웨이스트 바지나 꽉 끼는 벨트보다 여유 있는 하의를 권장합니다.",
            "<strong>1회용 바늘 + 정밀 깊이 확보</strong>: 피부 얕게 시술 시 발생할 수 있는 밀림 현상을 예방하도록 충분한 깊이와 각도로 시술합니다.",
            "<strong>샤워 후 완전 건조</strong>: 시술 후 물기가 고이지 않도록 생리식염수 세정 뒤 깨끗한 면봉·찬바람으로 건조해 주세요.",
        ],
        "service_name": "인천 구월동 배꼽피어싱 및 바디피어싱 시술",
    },
    {
        "filename": "face-piercing.html",
        "path": "/face-piercing.html",
        "category": "face",
        "nav_label": "입술·셉텀·페이스",
        "title": "인천 구월동 입술피어싱 · 셉텀 · 코 · 눈썹 피어싱 | 미니스 피어싱 구월점",
        "description": "인천 구월동 입술피어싱(애슐리·메두사·달리아·스네이크바이트), 셉텀, 코, 눈썹, 혀 피어싱 전문 미니스 피어싱 구월점. 얼굴 비율에 맞는 정밀 위치 마킹과 철저한 멸균 시술을 제공합니다.",
        "keywords": "구월동 입술피어싱, 인천 입술피어싱, 구월동 셉텀피어싱, 인천 코피어싱, 구월동 눈썹피어싱, 애슐리 피어싱, 메두사 피어싱, 달리아 피어싱, 미니스 피어싱 구월점",
        "h1": "인천 구월동 입술 · 셉텀 · 코 · 눈썹 페이스 피어싱",
        "badge": "FACE &amp; LIP PIERCING",
        "intro": "단 하나의 포인트로 분위기를 바꾸는 <strong>입술(애슐리·메두사·달리아·사이드립)</strong>, 스윗스팟을 정확히 찾는 <strong>셉텀</strong>, 깔끔한 <strong>코·눈썹 피어싱</strong>까지. <strong>미니스 피어싱 구월점</strong>은 얼굴 대칭과 입술 두께, 치아 닿임까지 고려해 편안하고 세련된 페이스 피어싱을 완성합니다.",
        "table_title": "페이스 피어싱 부위별 특징 &amp; 회복 기간",
        "table_rows": [
            ("입술 (애슐리·메두사·립)", "6 ~ 8주", "★★☆☆☆ (2/5)", "입술 두께와 붓기를 고려한 초기 라블렛 바길이 세팅"),
            ("달리아 / 스네이크바이트", "6 ~ 8주", "★★★☆☆ (3/5)", "좌우 완벽한 대칭 마킹으로 독보적인 무드 완성"),
            ("셉텀 (Septum)", "6 ~ 8주", "★★☆☆☆ (2/5)", "연골이 아닌 스윗스팟 정확한 위치 선정으로 통증 최소화"),
            ("코 피어싱 (Nostril)", "2 ~ 3개월", "★★☆☆☆ (2/5)", "콧망울 곡선에 밀착되는 미니 큐빅·링 스타일링"),
            ("눈썹 / 보조개 (Eyebrow)", "6 ~ 8주", "★★☆☆☆ (2/5)", "눈매 라인에 맞춘 자연스러운 각도 및 바나나바벨 세팅"),
        ],
        "tips_title": "페이스 피어싱 안전 관리 포인트",
        "tips": [
            "<strong>구강 부위 청결 유지</strong>: 입술·혀 피어싱 시술 후 1~2주는 식사 후 무알콜 가글이나 생리식염수로 헹궈 주세요.",
            "<strong>붓기 완화 후 바길이 다운사이징</strong>: 초기에는 붓기를 고려해 여유 있는 바로 시술하고, 2~3주 뒤 매장 방문 시 딱 맞는 짧은 바로 교체할 수 있습니다.",
            "<strong>화장품·클렌징폼 접촉 주의</strong>: 초기 회복 기간에는 시술 부위에 메이크업 제품이 직접 닿지 않도록 주의해 주세요.",
        ],
        "service_name": "인천 구월동 입술·셉텀·코·눈썹 페이스 피어싱 시술",
    },
    {
        "filename": "aftercare.html",
        "path": "/aftercare.html",
        "category": None,
        "nav_label": "피어싱 관리법",
        "title": "피어싱 관리법 · 회복기간 · 염증·살튀 대처 완벽 가이드 | 미니스 피어싱 구월점",
        "description": "피어싱 뚫고 나서 관리법 총정리! 부위별 회복기간, 샤워·머리감기 요령, 염증·붓기·살튀(육아종) 예방법과 첫 교체 시기까지 인천 구월동 미니스 피어싱 전문가가 알려드립니다.",
        "keywords": "피어싱 관리법, 피어싱 염증, 피어싱 살튀, 귀피어싱 회복기간, 피어싱 교체시기, 피어싱 소독, 구월동 피어싱, 미니스 피어싱 구월점",
        "h1": "피어싱 관리법 &amp; 염증·살튀 예방 완벽 가이드",
        "badge": "AFTERCARE &amp; HEALING GUIDE",
        "intro": "예쁜 피어싱을 오래 유지하는 비결의 50%는 정밀한 시술, 나머지 50%는 <strong>올바른 사후 관리</strong>입니다. 미니스 피어싱 구월점의 수많은 시술 경험을 바탕으로, 처음 피어싱하시는 분도 쉽게 따라 할 수 있는 핵심 관리 수칙을 정리했습니다.",
        "table_title": "시술 후 시기별 관리 &amp; 교체 타임라인",
        "table_rows": [
            ("시술 직후 ~ 1주일", "초기 집중 관리", "붓기·예민함 주의", "손 대지 않기 · 엎드려 자지 않기 · 술/사우나/수영 자제"),
            ("1주 ~ 4주", "안정화 단계", "완전 건조 핵심", "샤워 후 찬바람 드라이어 완전 건조 · 머리카락 걸림 주의"),
            ("4주 ~ 6주 (귓볼)", "1차 교체 가능", "통증·진물 없을 때", "매장 방문해 안전한 바길이 다운사이징 및 디자인 교체"),
            ("2 ~ 3개월 (연골)", "연골 안정화", "충분한 회복 권장", "귓바퀴·이너컨츠·트라거스 등 연골은 안정 후 링 교체 추천"),
        ],
        "tips_title": "염증·살튀(육아종)를 막는 6가지 절대 수칙",
        "tips": [
            "<strong>1. 절대 손으로 만지거나 돌리지 마세요</strong>: 예전 방식처럼 피어싱을 억지로 돌리면 아물던 내부 상처가 다시 찢어져 염증과 살튀의 가장 큰 원인이 됩니다.",
            "<strong>2. 샤워 후에는 반드시 찬바람으로 바짝 말리기</strong>: 물기가 남아 습해지면 세균이 번식하기 쉽습니다. 씻은 직후 드라이어 찬바람으로 30초 이상 건조해 주세요.",
            "<strong>3. 과도한 알코올·과산화수소 사용 금지</strong>: 매일 강한 소독약을 바르면 정상 재생 세포까지 자극됩니다. 흐르는 미온수나 멸균 생리식염수로 부드럽게 세정하세요.",
            "<strong>4. 시술 부위 쪽으로 눌려 자지 않기</strong>: 수면 중 압박이 지속되면 피어싱 각도가 틀어지거나 살튀가 올라옵니다. 도넛 베개(목베개)를 활용하면 매우 효과적입니다.",
            "<strong>5. 초기 음주·흡연·사우나·찜질방 1주일 자제</strong>: 혈류 확장과 열기는 붓기와 염증을 악화시킵니다.",
            "<strong>6. 붓기가 심하거나 이상 증상이 생기면 즉시 상담</strong>: 바가 너무 짧아 살을 파고들면 즉시 긴 바로 교체해야 합니다. 24시간 AI 매니저 또는 매장으로 바로 문의해 주세요.",
        ],
        "service_name": "피어싱 사후 관리 및 교체 케어 서비스",
    },
    {
        "filename": "price.html",
        "path": "/price.html",
        "category": None,
        "nav_label": "시술·매장안내",
        "title": "미니스 피어싱 구월점 시술 안내 · 14K 골드 · 멸균 시스템 · 오시는 길",
        "description": "인천 남동구 구월동 로데오거리(큰 올리브영 맞은편) 미니스 피어싱 구월점 매장 안내. 매일 11:00~22:00 연중무휴, 1회용 멸균바늘 시술, 14K 골드·티타늄·써지컬 주얼리, 실시간 AI 가격 문의.",
        "keywords": "미니스 피어싱 구월점, 구월동 피어싱 가격, 인천 피어싱 가격, 구월동 14K 피어싱, 구월동 로데오 피어싱, 인천 피어싱 잘하는곳, 구월동 피어싱 예약",
        "h1": "미니스 피어싱 구월점 시술·소재·매장 안내",
        "badge": "STUDIO INFO &amp; STERILIZATION",
        "intro": "<strong>미니스 피어싱 구월점</strong>은 인천 구월동 로데오거리 메인 스트리트(효명프라자 1층 111호, 큰 올리브영 맞은편)에 위치해 있습니다. <strong>매일 오전 11시부터 밤 10시까지</strong> 운영하며, 예약 없이 당일 방문 시술은 물론 24시간 AI 매니저를 통한 실시간 부위별 가격·예약 상담이 가능합니다.",
        "table_title": "취급 주얼리 소재 &amp; 시술 시스템 안내",
        "table_rows": [
            ("써지컬 스틸 (316L)", "의료용 스테인리스", "합리적·다양한 디자인", "가장 대중적인 기본 시술 및 데일리 스타일링 추천"),
            ("티타늄 (Titanium)", "초경량·저자극", "알레르기 안심 소재", "금속 알레르기가 민감하거나 연골·바디 초기 시술에 추천"),
            ("14K 골드 피어싱", "정품 골드 라인", "변색 없는 고급 광택", "오래 착용해도 변색 없는 프리미엄 데일리·선물용 귀테리어"),
            ("위생 · 멸균 시스템", "1회용 멸균 바늘", "UV·알코올 이중 소독", "모든 고객 앞 새 1회용 바늘 개봉 및 철저한 기구 멸균 관리"),
        ],
        "tips_title": "방문 전 자주 묻는 질문 &amp; 오시는 길",
        "tips": [
            "<strong>위치</strong>: 인천광역시 남동구 성말로 10 효명프라자 1층 111호 (구월동 로데오거리 큰 올리브영 맞은편 / 예술회관역·인천시청역 도보 이동 가능)",
            "<strong>영업시간</strong>: 매일 11:00 ~ 22:00 (당일 방문 및 시술 가능)",
            "<strong>정확한 부위별·주얼리별 가격 확인</strong>: 원하시는 부위와 소재(써지컬/티타늄/14K 골드)에 따라 달라지며, 하단 <strong>24시간 AI 가격 문의</strong> 또는 전화(0507-1339-5187)로 1초 만에 바로 안내받으실 수 있습니다.",
            "<strong>다국어 지원</strong>: 한국어 · English · 日本語 · Русский · العربية · 中文 6개 국어 홈페이지 및 상담 지원.",
        ],
        "service_name": "미니스 피어싱 구월점 피어싱 시술 및 주얼리 스타일링",
    },
]


def load_synced_posts():
    synced_path = os.path.join("images", "instagram_synced.json")
    if not os.path.exists(synced_path):
        return []
    with open(synced_path, "r", encoding="utf-8") as f:
        posts = json.load(f)

    # Sort newest first by shortcode numeric media ID
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

    def media_id_key(post):
        sc = str(post.get("id", "")).replace("sync_", "")
        val = 0
        for ch in sc:
            idx = alphabet.find(ch)
            if idx >= 0:
                val = (val * 64) + idx
        return val

    posts.sort(key=media_id_key, reverse=True)
    return posts


def clean_caption_snippet(raw_text, max_len=140):
    if not raw_text:
        return "인천 구월동 미니스 피어싱 구월점 시술 포트폴리오"
    text = re.sub(r"[━─―_]{3,}", " ", str(raw_text))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def extract_rss_title(post):
    desc = post.get("description", {})
    ko = desc.get("ko", "") if isinstance(desc, dict) else str(desc)
    first_line = ""
    for line in ko.splitlines():
        line = re.sub(r"[━─―_]{3,}", "", line).strip()
        if line and not line.startswith("#") and len(line) >= 4:
            first_line = line
            break
    if not first_line:
        cat_name = {"ear": "귀피어싱·귀테리어", "body": "배꼽·바디피어싱", "face": "입술·페이스피어싱"}.get(
            post.get("category"), "피어싱"
        )
        return f"미니스 피어싱 구월점 {cat_name} 시술 포트폴리오"
    if len(first_line) > 60:
        first_line = first_line[:59].rstrip() + "…"
    return f"[미니스 피어싱 구월점] {first_line}"


def parse_timestamp(ts_str):
    if ts_str:
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(ts_str, fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=KST)
                return dt
            except ValueError:
                continue
    return datetime.now(KST)


def build_portfolio_cards_html(posts, category, limit=12):
    if category:
        selected = [p for p in posts if p.get("category") == category][:limit]
    else:
        selected = posts[:6]

    if not selected:
        return ""

    cards = []
    for p in selected:
        img = html.escape(p.get("image", ""), quote=True)
        link = html.escape(p.get("link", "https://www.instagram.com/guwall.minis/"), quote=True)
        desc = p.get("description", {})
        ko = desc.get("ko", "") if isinstance(desc, dict) else str(desc)
        snippet = html.escape(clean_caption_snippet(ko, 95))
        alt = html.escape(clean_caption_snippet(ko, 60), quote=True)
        is_video = bool(p.get("video"))
        badge = '<span class="seo-vid-badge"><i class="fa-solid fa-play"></i> VIDEO</span>' if is_video else ""
        cards.append(
            f"""        <article class="seo-card" id="{html.escape(str(p.get('id', '')), quote=True)}">
          <a href="{link}" target="_blank" rel="noopener noreferrer" class="seo-card-media">
            <img src="{img}" alt="{alt}" loading="lazy" decoding="async">
            {badge}
          </a>
          <div class="seo-card-body">
            <p>{snippet}</p>
            <a href="{link}" target="_blank" rel="noopener noreferrer" class="seo-card-link">인스타그램 원본 보기 →</a>
          </div>
        </article>"""
        )

    section_heading = {
        "ear": "실제 구월동 귀피어싱 · 귀테리어 시술 포트폴리오",
        "body": "실제 인천 구월동 배꼽 · 바디피어싱 시술 포트폴리오",
        "face": "실제 인천 구월동 입술 · 셉텀 · 페이스 피어싱 시술 포트폴리오",
    }.get(category, "미니스 피어싱 구월점 최신 시술 포트폴리오")

    return f"""    <section class="seo-section">
      <h2>{section_heading}</h2>
      <p class="seo-section-sub">미니스 피어싱 구월점(@guwall.minis)에서 직접 시술한 최신 실제 포트폴리오입니다.</p>
      <div class="seo-portfolio-grid">
{chr(10).join(cards)}
      </div>
    </section>"""


def render_seo_page(page, synced_posts, today_iso):
    canonical = f"{SITE_URL}{page['path']}"
    nav_links_html = "\n".join(
        f'        <li><a href="{p["path"]}" class="{"active" if p["filename"] == page["filename"] else ""}">{p["nav_label"]}</a></li>'
        for p in SEO_PAGES
    )

    table_rows_html = "\n".join(
        f"""          <tr>
            <td><strong>{col1}</strong></td>
            <td>{col2}</td>
            <td>{col3}</td>
            <td>{col4}</td>
          </tr>"""
        for col1, col2, col3, col4 in page["table_rows"]
    )

    tips_html = "\n".join(f"        <li>{tip}</li>" for tip in page["tips"])
    portfolio_html = build_portfolio_cards_html(synced_posts, page["category"])

    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "미니스 피어싱 구월점", "item": f"{SITE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": page["nav_label"], "item": canonical},
                ],
            },
            {
                "@type": "Service",
                "name": page["service_name"],
                "description": page["description"],
                "areaServed": ["인천광역시", "인천 남동구 구월동", "부평구", "연수구 송도"],
                "provider": {
                    "@type": ["LocalBusiness", "BeautySalon"],
                    "name": "미니스 피어싱 구월점",
                    "url": f"{SITE_URL}/",
                    "telephone": "+82-507-1339-5187",
                    "image": f"{SITE_URL}/images/post_13.webp",
                    "priceRange": "₩₩",
                    "address": {
                        "@type": "PostalAddress",
                        "streetAddress": "성말로 10 효명프라자 1층 111호",
                        "addressLocality": "남동구",
                        "addressRegion": "인천광역시",
                        "postalCode": "21581",
                        "addressCountry": "KR",
                    },
                },
            },
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="{CSP_META}">
  <title>{html.escape(page['title'])}</title>
  <meta name="description" content="{html.escape(page['description'], quote=True)}">
  <meta name="keywords" content="{html.escape(page['keywords'], quote=True)}">
  <meta name="author" content="미니스 피어싱 구월점">
  <link rel="canonical" href="{canonical}">
  <meta name="google-site-verification" content="HJipTntAmk6uyXalRhxEqEDKy7qIDguujT1KbVTvGOA">
  <meta name="naver-site-verification" content="654cbfb017556157a6eae7b5e61bb55433f16418">

  <!-- Open Graph -->
  <meta property="og:type" content="article">
  <meta property="og:title" content="{html.escape(page['title'], quote=True)}">
  <meta property="og:description" content="{html.escape(page['description'], quote=True)}">
  <meta property="og:image" content="{SITE_URL}/images/post_13.webp">
  <meta property="og:url" content="{canonical}">
  <meta property="og:site_name" content="미니스 피어싱 구월점">
  <meta property="article:modified_time" content="{today_iso}T09:00:00+09:00">

  <!-- Favicons -->
  <link rel="icon" type="image/png" sizes="64x64" href="images/favicon.png">
  <link rel="apple-touch-icon" href="app_icon_1024.jpg">

  <!-- Fonts & Icons -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@500;700;800&family=Noto+Sans+KR:wght@400;500;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" integrity="{FA_SRI}" crossorigin="anonymous" referrerpolicy="no-referrer">

  <script type="application/ld+json">
{json.dumps(json_ld, ensure_ascii=False, indent=2)}
  </script>

  <style>
    :root {{
      --bg: #070709;
      --surface: #111116;
      --glass: rgba(255, 255, 255, 0.04);
      --border: rgba(255, 255, 255, 0.09);
      --pink: #ff2a7a;
      --purple: #9c27b0;
      --text: #f8fafc;
      --sub: #a1a1aa;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg);
      color: var(--text);
      font-family: 'Noto Sans KR', -apple-system, BlinkMacSystemFont, sans-serif;
      line-height: 1.7;
      word-break: keep-all;
    }}
    a {{ color: inherit; text-decoration: none; }}
    .seo-header {{
      position: sticky; top: 0; z-index: 50;
      background: rgba(7, 7, 9, 0.9);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
    }}
    .seo-header-inner {{
      max-width: 1120px; margin: 0 auto; padding: 14px 20px;
      display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
    }}
    .seo-logo {{
      font-family: 'Outfit', sans-serif; font-weight: 800; font-size: 1.3rem; letter-spacing: 0.08em;
      background: linear-gradient(135deg, #fff 0%, var(--pink) 100%);
      -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }}
    .seo-nav {{
      list-style: none; display: flex; gap: 14px; flex-wrap: wrap; font-size: 0.88rem;
    }}
    .seo-nav a {{
      color: var(--sub); padding: 6px 10px; border-radius: 18px; transition: 0.2s;
    }}
    .seo-nav a:hover, .seo-nav a.active {{
      color: #fff; background: rgba(255, 42, 122, 0.18);
    }}
    .seo-main {{ max-width: 1080px; margin: 0 auto; padding: 48px 20px 80px; }}
    .seo-breadcrumb {{ font-size: 0.84rem; color: var(--sub); margin-bottom: 18px; }}
    .seo-breadcrumb a:hover {{ color: var(--pink); }}
    .seo-hero {{
      background: linear-gradient(145deg, rgba(255, 42, 122, 0.12), rgba(156, 39, 176, 0.08));
      border: 1px solid rgba(255, 42, 122, 0.25);
      border-radius: 22px; padding: 36px 28px; margin-bottom: 42px;
    }}
    .seo-badge {{
      display: inline-block; font-family: 'Outfit', sans-serif; font-size: 0.78rem; font-weight: 700;
      letter-spacing: 0.1em; color: var(--pink); margin-bottom: 10px;
    }}
    .seo-hero h1 {{ font-size: clamp(1.6rem, 3.8vw, 2.4rem); line-height: 1.3; margin-bottom: 16px; }}
    .seo-hero p {{ color: #d4d4d8; font-size: 1rem; margin-bottom: 24px; }}
    .seo-cta-row {{ display: flex; gap: 12px; flex-wrap: wrap; }}
    .seo-btn {{
      display: inline-flex; align-items: center; gap: 8px; padding: 12px 22px; border-radius: 28px;
      font-weight: 700; font-size: 0.92rem; transition: 0.2s;
    }}
    .seo-btn-primary {{
      background: linear-gradient(135deg, var(--pink), var(--purple)); color: #fff;
      box-shadow: 0 6px 20px rgba(255, 42, 122, 0.35);
    }}
    .seo-btn-outline {{
      background: var(--glass); border: 1px solid var(--border); color: #fff;
    }}
    .seo-btn:hover {{ transform: translateY(-2px); }}
    .seo-section {{ margin-bottom: 48px; }}
    .seo-section h2 {{ font-size: 1.45rem; margin-bottom: 10px; }}
    .seo-section-sub {{ color: var(--sub); font-size: 0.92rem; margin-bottom: 20px; }}
    .seo-table-wrap {{
      overflow-x: auto; border-radius: 16px; border: 1px solid var(--border); background: var(--surface);
    }}
    table {{ width: 100%; border-collapse: collapse; min-width: 580px; }}
    th, td {{ padding: 14px 16px; text-align: left; border-bottom: 1px solid var(--border); font-size: 0.92rem; }}
    th {{ background: rgba(255, 42, 122, 0.08); color: #ff85b2; font-weight: 700; }}
    td {{ color: #e4e4e7; }}
    .seo-tips {{
      list-style: none; display: grid; gap: 14px;
      background: var(--surface); border: 1px solid var(--border); border-radius: 18px; padding: 26px;
    }}
    .seo-tips li {{ padding-left: 24px; position: relative; color: #d4d4d8; font-size: 0.95rem; }}
    .seo-tips li::before {{
      content: '✓'; position: absolute; left: 0; color: var(--pink); font-weight: 800;
    }}
    .seo-portfolio-grid {{
      display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 18px;
    }}
    .seo-card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px; overflow: hidden;
      display: flex; flex-direction: column;
    }}
    .seo-card-media {{ position: relative; display: block; aspect-ratio: 1; background: #000; overflow: hidden; }}
    .seo-card-media img {{ width: 100%; height: 100%; object-fit: cover; transition: 0.3s; }}
    .seo-card:hover .seo-card-media img {{ transform: scale(1.04); }}
    .seo-vid-badge {{
      position: absolute; top: 10px; right: 10px; background: rgba(0, 0, 0, 0.72); color: #fff;
      font-size: 0.7rem; font-weight: 700; padding: 4px 9px; border-radius: 14px;
    }}
    .seo-vid-badge i {{ color: var(--pink); margin-right: 4px; }}
    .seo-card-body {{ padding: 14px; display: flex; flex-direction: column; gap: 10px; flex: 1; justify-content: space-between; }}
    .seo-card-body p {{ font-size: 0.85rem; color: var(--sub); line-height: 1.5; }}
    .seo-card-link {{ font-size: 0.82rem; font-weight: 700; color: var(--pink); }}
    .seo-store-box {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 20px; padding: 28px;
      display: grid; gap: 10px;
    }}
    .seo-footer {{
      border-top: 1px solid var(--border); padding: 28px 20px; text-align: center; color: var(--sub); font-size: 0.84rem;
    }}
    .seo-footer-links {{ display: flex; justify-content: center; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }}
    .seo-footer-links a:hover {{ color: var(--pink); }}
  </style>
</head>
<body>
  <header class="seo-header">
    <div class="seo-header-inner">
      <a href="/" class="seo-logo">MINIS GUWOL</a>
      <ul class="seo-nav">
        <li><a href="/">홈</a></li>
{nav_links_html}
      </ul>
    </div>
  </header>

  <main class="seo-main">
    <nav class="seo-breadcrumb" aria-label="Breadcrumb">
      <a href="/">미니스 피어싱 구월점 홈</a> &rsaquo; <span>{page['nav_label']}</span>
    </nav>

    <section class="seo-hero">
      <span class="seo-badge">{page['badge']}</span>
      <h1>{page['h1']}</h1>
      <p>{page['intro']}</p>
      <div class="seo-cta-row">
        <a href="/#gallery" class="seo-btn seo-btn-primary"><i class="fa-solid fa-images"></i> 전체 포트폴리오 &amp; 24시간 AI 상담</a>
        <a href="tel:0507-1339-5187" class="seo-btn seo-btn-outline"><i class="fa-solid fa-phone"></i> 0507-1339-5187</a>
        <a href="https://www.instagram.com/guwall.minis/" target="_blank" rel="noopener noreferrer" class="seo-btn seo-btn-outline"><i class="fa-brands fa-instagram"></i> @guwall.minis</a>
      </div>
    </section>

    <section class="seo-section">
      <h2>{page['table_title']}</h2>
      <div class="seo-table-wrap">
        <table>
          <thead>
            <tr>
              <th>항목 / 부위</th>
              <th>기간 / 구분</th>
              <th>특징 / 통증</th>
              <th>전문가 안내</th>
            </tr>
          </thead>
          <tbody>
{table_rows_html}
          </tbody>
        </table>
      </div>
    </section>

    <section class="seo-section">
      <h2>{page['tips_title']}</h2>
      <ul class="seo-tips">
{tips_html}
      </ul>
    </section>

{portfolio_html}

    <section class="seo-store-box">
      <h2>미니스 피어싱 구월점 매장 정보</h2>
      <p><i class="fa-solid fa-location-dot" style="color: var(--pink); margin-right: 6px;"></i> <strong>주소</strong>: 인천 남동구 성말로 10 효명프라자 1층 111호 (구월동 로데오거리 큰 올리브영 맞은편)</p>
      <p><i class="fa-solid fa-clock" style="color: var(--pink); margin-right: 6px;"></i> <strong>영업시간</strong>: 매일 11:00 ~ 22:00 (예약 및 당일 방문 시술 가능)</p>
      <p><i class="fa-solid fa-phone" style="color: var(--pink); margin-right: 6px;"></i> <strong>문의 전화</strong>: <a href="tel:0507-1339-5187" style="color: #ff85b2; font-weight: 700;">0507-1339-5187</a></p>
      <div class="seo-cta-row" style="margin-top: 8px;">
        <a href="https://map.naver.com/v5/search/%EB%AF%B8%EB%8B%88%EC%8A%A4%20%ED%94%BC%EC%96%B4%EC%8B%B1%20%EA%B5%AC%EC%9B%94%EC%A0%90" target="_blank" rel="noopener noreferrer" class="seo-btn seo-btn-outline">네이버 지도 길찾기</a>
        <a href="https://www.google.com/maps/search/?api=1&amp;query=%EB%AF%B8%EB%8B%88%EC%8A%A4+%ED%94%BC%EC%96%B4%EC%8B%B1+%EA%B5%AC%EC%9B%94%EC%A0%90" target="_blank" rel="noopener noreferrer" class="seo-btn seo-btn-outline">Google 지도 길찾기</a>
      </div>
    </section>
  </main>

  <footer class="seo-footer">
    <div class="seo-footer-links">
      <a href="/">메인 홈페이지</a>
      <a href="/ear-piercing.html">귀피어싱·귀테리어</a>
      <a href="/body-piercing.html">배꼽·바디피어싱</a>
      <a href="/face-piercing.html">입술·셉텀·페이스</a>
      <a href="/aftercare.html">피어싱 관리법</a>
      <a href="/price.html">시술·매장안내</a>
    </div>
    <p>&copy; 2026 미니스 피어싱 구월점. All Rights Reserved. | 인천 남동구 성말로 10 1층 111호 | 0507-1339-5187</p>
  </footer>
  <script>
    (function() {{
      if (window.location.protocol === 'file:' || window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') return;
      try {{
        fetch('https://161.33.208.191.sslip.io/api/analytics/visit', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ path: window.location.pathname || '/', referrer: document.referrer || '' }}),
          keepalive: true
        }}).catch(function() {{}});
      }} catch (_) {{}}
    }})();
  </script>
</body>
</html>
"""


def build_intl_seo_pages(synced_posts, today_iso):
    intl_configs = [
        {
            "filename": "en-incheon-piercing.html",
            "path": "/en-incheon-piercing.html",
            "lang": "en",
            "title": "Minis Piercing Guwol | Best Piercing Shop in Incheon (Ear Curation, Belly, Lip, Septum)",
            "description": "Minis Piercing Guwol in Incheon Guwol-dong Rodeo (near Songdo & Incheon Airport). Single-use sterile needles, 14K gold & titanium ear curation, helix, conch, tragus, industrial, navel & lip piercing. Walk-ins welcome daily 11:00-22:00.",
            "keywords": "Incheon piercing, Guwol-dong piercing, Songdo piercing, piercing shop Korea, ear curation Incheon, belly piercing Incheon, septum piercing Incheon, 14K gold piercing Korea, Minis Piercing Guwol",
            "badge": "INCHEON PREMIER PIERCING STUDIO",
            "h1": "Minis Piercing Guwol — Incheon Piercing &amp; Ear Curation",
            "intro": "Looking for a clean, foreigner-friendly piercing shop in <strong>Incheon (Guwol-dong Rodeo, easy access from Songdo, Bupyeong &amp; Incheon Airport)</strong>? <strong>Minis Piercing Guwol</strong> uses 100% single-use sterile needles, UV-C + medical alcohol sterilization, and hypoallergenic <strong>14K Gold, Titanium &amp; 316L Surgical Steel</strong>. Open daily 11:00–22:00, walk-ins welcome!",
            "cta_home": "Full Portfolio &amp; 24/7 AI Chat",
            "cta_call": "Call 0507-1339-5187",
            "services_title": "Popular Piercing Services &amp; Healing Guide",
            "services": [
                ("Ear Piercing &amp; Curation", "Lobe, Helix, Inner Conch, Flat, Tragus, Rook, Industrial", "4 weeks – 4 months", "Custom ear styling matched to your anatomy"),
                ("Body Piercing", "Navel (Belly), Micro Dermal, Collarbone, Surface", "2 – 6 months", "Precision depth &amp; angle to prevent rejection"),
                ("Face &amp; Lip Piercing", "Septum, Nostril, Ashley, Medusa, Dahlia, Eyebrow", "6 – 8 weeks", "Sweet-spot septum &amp; custom swelling-safe labrets"),
                ("Jewelry Materials", "14K Gold, Implant-Grade Titanium, 316L Surgical Steel", "Allergy-Safe", "Downsizing &amp; jewelry swaps available in-store"),
            ],
            "portfolio_title": "Latest Real Piercing Work (@guwall.minis)",
            "view_insta": "View on Instagram →",
            "visit_title": "Visit Minis Piercing Guwol (Incheon)",
            "addr_label": "Address",
            "addr_val": "Room 111, 1F Hyomyeong Plaza, 10 Seongmal-ro, Namdong-gu, Incheon (Opposite Big Olive Young, Guwol-dong Rodeo)",
            "hours_label": "Hours",
            "hours_val": "Open Daily 11:00 – 22:00 (Walk-ins &amp; Same-day Piercing Welcome)",
            "map_google": "Open in Google Maps",
            "map_naver": "Open in Naver Map",
        },
        {
            "filename": "ru-incheon-piercing.html",
            "path": "/ru-incheon-piercing.html",
            "lang": "ru",
            "title": "Пирсинг в Инчхоне — Minis Piercing Guwol (Уши, Пупок, Губы, Септум, 14K Золото)",
            "description": "Студия пирсинга Minis Piercing в Инчхоне (район Гувольдон Родео, рядом с Хамбак и Сондо). Одноразовые стерильные иглы, титан и золото 14K, прокол ушей, хряща, индастриал, пупка, губ и септума. Ежедневно 11:00–22:00.",
            "keywords": "пирсинг Инчхон, пирсинг Корея, пирсинг Гувольдон, пирсинг Хамбак, прокол ушей Инчхон, пирсинг пупка Инчхон, пирсинг губы Инчхон, септум Инчхон, Minis Piercing",
            "badge": "ПИРСИНГ В ИНЧХОНЕ • MINIS GUWOL",
            "h1": "Профессиональный пирсинг в Инчхоне — Minis Piercing Guwol",
            "intro": "Ищете стерильную и стильную студию пирсинга в <strong>Инчхоне (район Гувольдон Родео, удобно добираться из Хамбака, Сондо и Бупёна)</strong>? В <strong>Minis Piercing Guwol</strong> мы работаем исключительно <strong>одноразовыми стерильными иглами</strong>, используем УФ-стерилизацию и украшения из <strong>титана, золота 14K и хирургической стали 316L</strong>. Работаем ежедневно с 11:00 до 22:00!",
            "cta_home": "Портфолио и 24/7 AI-чат",
            "cta_call": "Позвонить 0507-1339-5187",
            "services_title": "Популярные виды пирсинга и сроки заживления",
            "services": [
                ("Пирсинг ушей", "Мочка, Хеликс, Конч, Флэт, Трагус, Рук, Индастриал", "4 нед. – 4 мес.", "Индивидуальный подбор проколов и украшений"),
                ("Пирсинг тела", "Пупок, Микродермал, Ключица, Сёрфейс", "2 – 6 мес.", "Точный угол и глубина для быстрого заживления"),
                ("Пирсинг лица и губ", "Септум, Крыло носа, Эшли, Медуза, Далия, Бровь", "6 – 8 нед.", "Аккуратная разметка и замена длины штанги"),
                ("Украшения", "Золото 14K, Титан, Хирургическая сталь 316L", "Гипоаллергенно", "Замена украшений и консультация по уходу"),
            ],
            "portfolio_title": "Свежие работы студии (@guwall.minis)",
            "view_insta": "Смотреть в Instagram →",
            "visit_title": "Как нас найти (Инчхон, Гувольдон)",
            "addr_label": "Адрес",
            "addr_val": "Incheon, Namdong-gu, Seongmal-ro 10, Hyomyeong Plaza 1F, 111 (напротив большого Olive Young, Guwol-dong Rodeo)",
            "hours_label": "Часы работы",
            "hours_val": "Ежедневно 11:00 – 22:00 (можно без предварительной записи)",
            "map_google": "Открыть в Google Maps",
            "map_naver": "Открыть в Naver Map",
        },
        {
            "filename": "ja-incheon-piercing.html",
            "path": "/ja-incheon-piercing.html",
            "lang": "ja",
            "title": "仁川・九月洞ピアッシング専門 — ミニスピアッシング九月店 (軟骨・へそ・口・14Kゴールド)",
            "description": "韓国・仁川（インチョン）九月洞ロデオ通りのピアッシング専門店ミニスピアッシング九月店。使い捨て滅菌ニードル、14Kゴールド・チタン対応、ヘリックス・インナーコンク・トラガス・インダストリアル・へそ・口ピアス当日施術OK。毎日11:00〜22:00営業。",
            "keywords": "仁川 ピアス, 韓国 ピアッシング, 九月洞 ピアス, 仁川空港 ピアス, 軟骨ピアス 韓国, ヘリックス, インナーコンク, へそピアス 韓国, ミニスピアッシング九月店",
            "badge": "INCHEON PIERCING STUDIO • 日本語ガイド",
            "h1": "仁川・九月洞ピアッシング＆カスタム耳コーデ専門 — ミニスピアッシング九月店",
            "intro": "韓国・<strong>仁川（九月洞ロデオ通り／松島・仁川空港エリアからアクセス良好）</strong>で安心・衛生的なピアスショップをお探しですか？<strong>ミニスピアッシング九月店</strong>では、100%<strong>使い捨て滅菌ニードル</strong>とUV消毒、アレルギーに配慮した<strong>14Kゴールド・チタン・316Lサージカルスチール</strong>を取り揃えています。毎日11:00〜22:00、予約なし当日施術も歓迎です！",
            "cta_home": "ポートフォリオ＆24時間AI相談",
            "cta_call": "電話 0507-1339-5187",
            "services_title": "人気ピアッシング部位＆ケア期間ガイド",
            "services": [
                ("耳ピアス＆カスタムコーデ", "耳たぶ・ヘリックス・インナーコンク・アウターコンク・トラガス・ルック・インダストリアル", "4週間〜4ヶ月", "耳の形・顔立ちに合わせた1:1角度デザイン"),
                ("ボディピアス", "へそピアス・マイクロダーマル・鎖骨・サーフェイス", "2〜6ヶ月", "排除を防ぐ精密な深さと角度で安全に施術"),
                ("フェイス＆リップ", "セプタム・鼻・アシュリー・メデューサ・ダリア・眉", "6〜8週間", "腫れを考慮したラブレット・スイートスポット施術"),
                ("ジュエリー素材", "14Kゴールド・医療用チタン・316Lサージカル", "低アレルギー", "バーの長さ調整・ダウンサイズ交換対応"),
            ],
            "portfolio_title": "最新の施術ポートフォリオ (@guwall.minis)",
            "view_insta": "Instagramで見る →",
            "visit_title": "アクセス・店舗案内（仁川・九月洞）",
            "addr_label": "住所",
            "addr_val": "仁川広域市南東区城末路10 孝明プラザ1階 111号（九月洞ロデオ通り・大きいオリーブヤング向かい側）",
            "hours_label": "営業時間",
            "hours_val": "毎日 11:00 〜 22:00（年中無休・当日来店OK）",
            "map_google": "Googleマップで見る",
            "map_naver": "NAVERマップで見る",
        },
        {
            "filename": "ar-incheon-piercing.html",
            "path": "/ar-incheon-piercing.html",
            "lang": "ar",
            "dir": "rtl",
            "title": "مينيس بيرسينغ إنتشون — صالون ثقب الأذن والجسم في كوريا (ذهب 14K وتيتانيوم معقم)",
            "description": "صالون مينيس بيرسينغ غوول في إنتشون (كوريا الجنوبية). إبر معقمة للاستخدام الفردي، ذهب 14 قيراط وتيتانيوم طبي، تنسيق ثقب الأذن، السرة، الشفاه والأنف يومياً من 11:00 إلى 22:00.",
            "keywords": "ثقب الأذن إنتشون, بيرسينغ كوريا, ثقب السرة كوريا, ثقب الغضروف, ذهب 14 قيراط, Minis Piercing Incheon",
            "badge": "صالون ثقب معقم في إنتشون • كوريا",
            "h1": "مينيس بيرسينغ غوول — ثقب الأذن والجسم الاحترافي في إنتشون",
            "intro": "هل تبحث عن صالون ثقب نظيف وموثوق في <strong>إنتشون (شارع غوول دونغ روديو، قريب من سونغدو ومطار إنتشون)</strong>؟ في <strong>مينيس بيرسينغ غوول</strong> نستخدم <strong>إبراً معقمة للاستخدام مرة واحدة 100%</strong> مع تعقيم بالأشعة فوق البنفسجية ومجوهرات <strong>ذهب 14 قيراط وتيتانيوم وفولاذ جراحي</strong>. مفتوح يومياً 11:00 – 22:00.",
            "cta_home": "معرض الأعمال والاستشارة الذكية 24/7",
            "cta_call": "اتصل 0507-1339-5187",
            "services_title": "خدمات الثقب الشائعة وفترات الشفاء",
            "services": [
                ("ثقب وتنسيق الأذن", "شحمة الأذن، هيليكس، كونش، تراغوس، روك، صناعي", "4 أسابيع – 4 أشهر", "تصميم مخصص يناسب شكل الأذن والوجه"),
                ("ثقب الجسم", "ثقب السرة، مايكرو ديرمال، الترقوة", "2 – 6 أشهر", "عمق وزاوية دقيقة لضمان شفاء آمن"),
                ("ثقب الوجه والشفاه", "سبتوم، الأنف، آشلي، ميدوسا، الحاجب", "6 – 8 أسابيع", "تحديد دقيق ومجوهرات مريحة للتورم"),
                ("خامات المجوهرات", "ذهب 14 قيراط، تيتانيوم طبي، فولاذ 316L", "آمن للحساسية", "تبديل طول القضيب والمتابعة بعد الثقب"),
            ],
            "portfolio_title": "أحدث أعمالنا الحقيقية (@guwall.minis)",
            "view_insta": "عرض على إنستغرام ←",
            "visit_title": "موقع المتجر وساعات العمل (إنتشون)",
            "addr_label": "العنوان",
            "addr_val": "Incheon, Namdong-gu, Seongmal-ro 10, Hyomyeong Plaza 1F #111 (مقابل أوليف يونغ الكبير، غوول دونغ روديو)",
            "hours_label": "ساعات العمل",
            "hours_val": "يومياً 11:00 صباحاً – 10:00 مساءً (نرحب بالزيارة الفورية)",
            "map_google": "افتح في خرائط جوجل",
            "map_naver": "افتح في خرائط نيفر",
        },
        {
            "filename": "zh-incheon-piercing.html",
            "path": "/zh-incheon-piercing.html",
            "lang": "zh-Hans",
            "data_lang": "zh",
            "title": "韩国仁川九月洞专业穿孔店 — Minis Piercing（耳饰搭配·肚脐·唇钉·14K金）",
            "description": "韩国仁川九月洞罗德奥街 Minis Piercing 专业穿孔店（近松岛、仁川机场）。100%一次性无菌针头、UV消毒、14K纯金/钛金定制耳饰搭配、耳骨·工业对穿·肚脐·唇钉当天穿孔，每日11:00-22:00营业。",
            "keywords": "仁川穿孔, 韩国打耳洞, 仁川打耳洞, 九月洞穿孔, 韩国耳饰搭配, 肚脐穿孔 仁川, 唇钉 仁川, 14K金穿孔, Minis Piercing",
            "badge": "韩国仁川专业无菌穿孔工作室",
            "h1": "韩国仁川九月洞专业穿孔 &amp; 定制耳饰搭配 — Minis Piercing",
            "intro": "想在<strong>韩国仁川（九月洞罗德奥街，近松岛与仁川机场）</strong>找一家卫生又高级的穿孔店吗？<strong>Minis Piercing 九月店</strong>坚持100%使用<strong>一次性无菌穿孔针</strong>与UV紫外线消毒，提供防过敏<strong>14K纯金、医用钛金及316L医用钢</strong>饰品。每日11:00–22:00营业，支持当天到店穿孔！",
            "cta_home": "查看作品集 &amp; 24小时AI咨询",
            "cta_call": "电话 0507-1339-5187",
            "services_title": "热门穿孔部位与恢复周期指南",
            "services": [
                ("耳部穿孔 &amp; 定制耳饰墙", "耳垂、耳轮、内耳廓、平坦区、耳屏、洛克、工业对穿", "4周 – 4个月", "根据耳骨轮廓与脸型1对1精准定位设计"),
                ("身体穿孔", "肚脐穿孔、微表皮埋钉(Dermal)、锁骨穿孔", "2 – 6个月", "精准深度与角度，降低排异风险"),
                ("面部与唇部穿孔", "鼻中隔(Septum)、鼻翼、Ashley/Medusa唇钉、眉钉", "6 – 8周", "贴合唇线与鼻部结构，支持消肿后换短杆"),
                ("饰品材质", "14K纯金、医用钛金、316L医用钢", "防过敏材质", "提供杆长更换与术后专业护理指导"),
            ],
            "portfolio_title": "最新实拍穿孔作品 (@guwall.minis)",
            "view_insta": "在 Instagram 查看原帖 →",
            "visit_title": "门店地址与营业时间（韩国仁川）",
            "addr_label": "门店地址",
            "addr_val": "仁川广域市南洞区城末路10号 孝明广场1楼111室（九月洞罗德奥街 大型 Olive Young 对面）",
            "hours_label": "营业时间",
            "hours_val": "每日 11:00 – 22:00（全年无休，支持直接到店）",
            "map_google": "在 Google 地图查看",
            "map_naver": "在 Naver 地图查看",
        },
    ]

    for cfg in intl_configs:
        lang = cfg["lang"]
        data_lang = cfg.get("data_lang", lang)
        dir_attr = ' dir="rtl"' if cfg.get("dir") == "rtl" else ""
        canonical = f"{SITE_URL}{cfg['path']}"
        rows_html = "\n".join(
            f"          <tr><td><strong>{c1}</strong></td><td>{c2}</td><td>{c3}</td><td>{c4}</td></tr>"
            for c1, c2, c3, c4 in cfg["services"]
        )
        cards = []
        for p in synced_posts[:9]:
            img = html.escape(p.get("image", ""), quote=True)
            link = html.escape(p.get("link", "https://www.instagram.com/guwall.minis/"), quote=True)
            desc_obj = p.get("description", {})
            txt = desc_obj.get(data_lang, desc_obj.get("en", desc_obj.get("ko", ""))) if isinstance(desc_obj, dict) else str(desc_obj)
            snippet = html.escape(clean_caption_snippet(txt, 95))
            alt = html.escape(clean_caption_snippet(txt, 60), quote=True)
            badge = '<span class="seo-vid-badge"><i class="fa-solid fa-play"></i> VIDEO</span>' if p.get("video") else ""
            cards.append(
                f"""        <article class="seo-card">
          <a href="{link}" target="_blank" rel="noopener noreferrer" class="seo-card-media">
            <img src="{img}" alt="{alt}" loading="lazy" decoding="async">
            {badge}
          </a>
          <div class="seo-card-body">
            <p>{snippet}</p>
            <a href="{link}" target="_blank" rel="noopener noreferrer" class="seo-card-link">{cfg['view_insta']}</a>
          </div>
        </article>"""
            )
        json_ld = {
            "@context": "https://schema.org",
            "@type": ["LocalBusiness", "BeautySalon"],
            "name": "Minis Piercing Guwol",
            "url": canonical,
            "description": cfg["description"],
            "telephone": "+82-507-1339-5187",
            "priceRange": "₩₩",
            "image": f"{SITE_URL}/images/post_13.webp",
            "address": {
                "@type": "PostalAddress",
                "streetAddress": "10 Seongmal-ro, Hyomyeong Plaza 1F #111, Guwol-dong",
                "addressLocality": "Namdong-gu",
                "addressRegion": "Incheon",
                "postalCode": "21581",
                "addressCountry": "KR",
            },
            "sameAs": ["https://www.instagram.com/guwall.minis/"],
        }
        page_html = f"""<!DOCTYPE html>
<html lang="{lang}"{dir_attr}>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="{CSP_META}">
  <title>{html.escape(cfg['title'])}</title>
  <meta name="description" content="{html.escape(cfg['description'], quote=True)}">
  <meta name="keywords" content="{html.escape(cfg['keywords'], quote=True)}">
  <link rel="canonical" href="{canonical}">
  <link rel="alternate" hreflang="ko" href="{SITE_URL}/">
  <link rel="alternate" hreflang="en" href="{SITE_URL}/en-incheon-piercing.html">
  <link rel="alternate" hreflang="ja" href="{SITE_URL}/ja-incheon-piercing.html">
  <link rel="alternate" hreflang="ru" href="{SITE_URL}/ru-incheon-piercing.html">
  <link rel="alternate" hreflang="ar" href="{SITE_URL}/ar-incheon-piercing.html">
  <link rel="alternate" hreflang="zh-Hans" href="{SITE_URL}/zh-incheon-piercing.html">
  <link rel="alternate" hreflang="x-default" href="{SITE_URL}/">
  <meta name="google-site-verification" content="HJipTntAmk6uyXalRhxEqEDKy7qIDguujT1KbVTvGOA">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{html.escape(cfg['title'], quote=True)}">
  <meta property="og:description" content="{html.escape(cfg['description'], quote=True)}">
  <meta property="og:image" content="{SITE_URL}/images/post_13.webp">
  <meta property="og:url" content="{canonical}">
  <link rel="icon" type="image/png" sizes="64x64" href="images/favicon.png">
  <link rel="apple-touch-icon" href="app_icon_1024.jpg">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@500;700;800&family=Noto+Sans:wght@400;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" integrity="{FA_SRI}" crossorigin="anonymous" referrerpolicy="no-referrer">
  <script type="application/ld+json">
{json.dumps(json_ld, ensure_ascii=False, indent=2)}
  </script>
  <style>
    :root {{ --bg:#070709; --surface:#111116; --glass:rgba(255,255,255,0.04); --border:rgba(255,255,255,0.09); --pink:#ff2a7a; --purple:#9c27b0; --text:#f8fafc; --sub:#a1a1aa; }}
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    body {{ background:var(--bg); color:var(--text); font-family:'Noto Sans','Outfit',sans-serif; line-height:1.7; }}
    a {{ color:inherit; text-decoration:none; }}
    .seo-header {{ position:sticky; top:0; z-index:50; background:rgba(7,7,9,0.92); backdrop-filter:blur(12px); border-bottom:1px solid var(--border); }}
    .seo-header-inner {{ max-width:1120px; margin:0 auto; padding:14px 20px; display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }}
    .seo-logo {{ font-family:'Outfit',sans-serif; font-weight:800; font-size:1.3rem; letter-spacing:0.08em; background:linear-gradient(135deg,#fff 0%,var(--pink) 100%); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }}
    .seo-nav {{ list-style:none; display:flex; gap:10px; font-size:0.86rem; }}
    .seo-nav a {{ color:var(--sub); padding:6px 12px; border-radius:18px; }}
    .seo-nav a:hover, .seo-nav a.active {{ color:#fff; background:rgba(255,42,122,0.2); }}
    .seo-main {{ max-width:1080px; margin:0 auto; padding:44px 20px 80px; }}
    .seo-hero {{ background:linear-gradient(145deg,rgba(255,42,122,0.12),rgba(156,39,176,0.08)); border:1px solid rgba(255,42,122,0.25); border-radius:22px; padding:34px 26px; margin-bottom:40px; }}
    .seo-badge {{ display:inline-block; font-family:'Outfit',sans-serif; font-size:0.78rem; font-weight:700; letter-spacing:0.1em; color:var(--pink); margin-bottom:10px; }}
    .seo-hero h1 {{ font-size:clamp(1.5rem,3.6vw,2.3rem); line-height:1.3; margin-bottom:14px; }}
    .seo-hero p {{ color:#d4d4d8; margin-bottom:22px; }}
    .seo-cta-row {{ display:flex; gap:12px; flex-wrap:wrap; }}
    .seo-btn {{ display:inline-flex; align-items:center; gap:8px; padding:12px 22px; border-radius:28px; font-weight:700; font-size:0.9rem; transition:0.2s; }}
    .seo-btn-primary {{ background:linear-gradient(135deg,var(--pink),var(--purple)); color:#fff; box-shadow:0 6px 20px rgba(255,42,122,0.35); }}
    .seo-btn-outline {{ background:var(--glass); border:1px solid var(--border); color:#fff; }}
    .seo-section {{ margin-bottom:44px; }}
    .seo-section h2 {{ font-size:1.4rem; margin-bottom:14px; }}
    .seo-table-wrap {{ overflow-x:auto; border-radius:16px; border:1px solid var(--border); background:var(--surface); }}
    table {{ width:100%; border-collapse:collapse; min-width:560px; }}
    th, td {{ padding:14px 16px; text-align:left; border-bottom:1px solid var(--border); font-size:0.9rem; }}
    th {{ background:rgba(255,42,122,0.08); color:#ff85b2; }}
    .seo-portfolio-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:18px; }}
    .seo-card {{ background:var(--surface); border:1px solid var(--border); border-radius:16px; overflow:hidden; display:flex; flex-direction:column; }}
    .seo-card-media {{ position:relative; display:block; aspect-ratio:1; background:#000; overflow:hidden; }}
    .seo-card-media img {{ width:100%; height:100%; object-fit:cover; }}
    .seo-vid-badge {{ position:absolute; top:10px; right:10px; background:rgba(0,0,0,0.72); color:#fff; font-size:0.7rem; font-weight:700; padding:4px 9px; border-radius:14px; }}
    .seo-vid-badge i {{ color:var(--pink); margin-right:4px; }}
    .seo-card-body {{ padding:14px; display:flex; flex-direction:column; gap:10px; flex:1; justify-content:space-between; }}
    .seo-card-body p {{ font-size:0.84rem; color:var(--sub); }}
    .seo-card-link {{ font-size:0.82rem; font-weight:700; color:var(--pink); }}
    .seo-store-box {{ background:var(--surface); border:1px solid var(--border); border-radius:20px; padding:26px; display:grid; gap:10px; }}
    .seo-footer {{ border-top:1px solid var(--border); padding:26px 20px; text-align:center; color:var(--sub); font-size:0.84rem; }}
  </style>
</head>
<body>
  <header class="seo-header">
    <div class="seo-header-inner">
      <a href="/" class="seo-logo">MINIS GUWOL</a>
      <ul class="seo-nav">
        <li><a href="/">KO</a></li>
        <li><a href="/en-incheon-piercing.html" class="{'active' if lang == 'en' else ''}">EN</a></li>
        <li><a href="/ja-incheon-piercing.html" class="{'active' if lang == 'ja' else ''}">日本語</a></li>
        <li><a href="/ru-incheon-piercing.html" class="{'active' if lang == 'ru' else ''}">RU</a></li>
        <li><a href="/ar-incheon-piercing.html" class="{'active' if lang == 'ar' else ''}">العربية</a></li>
        <li><a href="/zh-incheon-piercing.html" class="{'active' if lang == 'zh-Hans' else ''}">中文</a></li>
        <li><a href="/qr.html">QR</a></li>
      </ul>
    </div>
  </header>
  <main class="seo-main">
    <section class="seo-hero">
      <span class="seo-badge">{cfg['badge']}</span>
      <h1>{cfg['h1']}</h1>
      <p>{cfg['intro']}</p>
      <div class="seo-cta-row">
        <a href="/?openChat=1" class="seo-btn seo-btn-primary"><i class="fa-solid fa-comments"></i> {cfg['cta_home']}</a>
        <a href="tel:0507-1339-5187" class="seo-btn seo-btn-outline"><i class="fa-solid fa-phone"></i> {cfg['cta_call']}</a>
        <a href="https://www.instagram.com/guwall.minis/" target="_blank" rel="noopener noreferrer" class="seo-btn seo-btn-outline"><i class="fa-brands fa-instagram"></i> @guwall.minis</a>
      </div>
    </section>
    <section class="seo-section">
      <h2>{cfg['services_title']}</h2>
      <div class="seo-table-wrap">
        <table>
          <thead><tr><th>Service</th><th>Placements / Options</th><th>Healing</th><th>Highlights</th></tr></thead>
          <tbody>
{rows_html}
          </tbody>
        </table>
      </div>
    </section>
    <section class="seo-section">
      <h2>{cfg['portfolio_title']}</h2>
      <div class="seo-portfolio-grid">
{chr(10).join(cards)}
      </div>
    </section>
    <section class="seo-store-box">
      <h2>{cfg['visit_title']}</h2>
      <p><strong>{cfg['addr_label']}:</strong> {cfg['addr_val']}</p>
      <p><strong>{cfg['hours_label']}:</strong> {cfg['hours_val']}</p>
      <div class="seo-cta-row" style="margin-top:6px;">
        <a href="https://www.google.com/maps/search/?api=1&amp;query=Minis+Piercing+Guwol+Incheon" target="_blank" rel="noopener noreferrer" class="seo-btn seo-btn-outline">{cfg['map_google']}</a>
        <a href="https://map.naver.com/v5/search/%EB%AF%B8%EB%8B%88%EC%8A%A4%20%ED%94%BC%EC%96%B4%EC%8B%B1%20%EA%B5%AC%EC%9B%94%EC%A0%90" target="_blank" rel="noopener noreferrer" class="seo-btn seo-btn-outline">{cfg['map_naver']}</a>
      </div>
    </section>
  </main>
  <footer class="seo-footer">
    <p>&copy; 2026 Minis Piercing Guwol (Incheon, South Korea) | 0507-1339-5187 | <a href="/" style="color:var(--pink);">minisguwall.shop</a></p>
  </footer>
  <script>
    (function() {{
      if (window.location.protocol === 'file:' || window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') return;
      try {{
        fetch('https://161.33.208.191.sslip.io/api/analytics/visit', {{
          method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ path: window.location.pathname || '/', referrer: document.referrer || '' }}),
          keepalive: true
        }}).catch(function() {{}});
      }} catch (_) {{}}
    }})();
  </script>
</body>
</html>
"""
        with open(cfg["filename"], "w", encoding="utf-8") as f:
            f.write(page_html)
        print(f"Generated international SEO page: {cfg['filename']}")


def build_qr_hub_page():
    qr_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="{CSP_META}">
  <title>미니스 피어싱 구월점 | 리뷰 · AI 관리법 상담 · 인스타 원터치 안내</title>
  <meta name="description" content="미니스 피어싱 구월점 방문 고객님 전용 링크 허브. 네이버 영수증 사진 리뷰, 24시간 AI 관리법·가격 상담, 피어싱 사후관리 가이드, 인스타그램, 길찾기 바로가기.">
  <link rel="canonical" href="{SITE_URL}/qr.html">
  <meta name="google-site-verification" content="HJipTntAmk6uyXalRhxEqEDKy7qIDguujT1KbVTvGOA">
  <meta name="naver-site-verification" content="654cbfb017556157a6eae7b5e61bb55433f16418">
  <link rel="icon" type="image/png" sizes="64x64" href="images/favicon.png">
  <link rel="apple-touch-icon" href="app_icon_1024.jpg">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@600;800&family=Noto+Sans+KR:wght@400;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" integrity="{FA_SRI}" crossorigin="anonymous" referrerpolicy="no-referrer">
  <style>
    :root {{ --bg:#070709; --surface:#121218; --border:rgba(255,255,255,0.1); --pink:#ff2a7a; --purple:#9c27b0; --text:#f8fafc; --sub:#a1a1aa; }}
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    body {{
      min-height:100vh; background:radial-gradient(circle at top, rgba(255,42,122,0.12), var(--bg) 48%);
      color:var(--text); font-family:'Noto Sans KR','Outfit',sans-serif;
      display:flex; justify-content:center; padding:32px 16px 48px; word-break:keep-all;
    }}
    .hub {{ width:100%; max-width:460px; display:flex; flex-direction:column; gap:14px; }}
    .hub-head {{ text-align:center; padding:10px 8px 6px; }}
    .hub-avatar {{
      width:78px; height:78px; border-radius:50%; margin:0 auto 12px; object-fit:cover;
      border:2px solid var(--pink); box-shadow:0 0 24px rgba(255,42,122,0.45);
    }}
    .hub-head h1 {{ font-size:1.35rem; font-weight:800; margin-bottom:6px; }}
    .hub-head p {{ font-size:0.86rem; color:#e4e4e7; }}
    .hub-tip {{
      background:rgba(255,42,122,0.1); border:1px dashed rgba(255,42,122,0.45);
      border-radius:14px; padding:12px 14px; font-size:0.82rem; color:#ffd1e3; text-align:center; line-height:1.5;
    }}
    .hub-btn {{
      display:flex; align-items:center; gap:14px; padding:16px 18px; border-radius:16px;
      background:var(--surface); border:1px solid var(--border); color:#fff; text-decoration:none;
      transition:transform 0.2s, border-color 0.2s, box-shadow 0.2s;
    }}
    .hub-btn:hover {{ transform:translateY(-2px); border-color:var(--pink); box-shadow:0 8px 24px rgba(255,42,122,0.22); }}
    .hub-btn.primary {{ background:linear-gradient(135deg, var(--pink), var(--purple)); border:none; box-shadow:0 8px 26px rgba(255,42,122,0.38); }}
    .hub-btn.naver {{ background:linear-gradient(135deg, #03c75a, #029f48); border:none; }}
    .hub-icon {{ width:36px; height:36px; border-radius:10px; background:rgba(255,255,255,0.14); display:flex; align-items:center; justify-content:center; font-size:1.1rem; flex-shrink:0; }}
    .hub-txt {{ display:flex; flex-direction:column; gap:2px; }}
    .hub-txt strong {{ font-size:0.95rem; }}
    .hub-txt span {{ font-size:0.78rem; opacity:0.85; }}
    .hub-lang {{ display:flex; justify-content:center; gap:10px; margin-top:6px; font-size:0.8rem; color:var(--sub); }}
    .hub-lang a {{ padding:6px 12px; border-radius:16px; border:1px solid var(--border); color:#e4e4e7; text-decoration:none; }}
    .hub-foot {{ text-align:center; font-size:0.76rem; color:var(--sub); margin-top:10px; line-height:1.6; }}
  </style>
</head>
<body>
  <main class="hub">
    <div class="hub-head">
      <img src="app_icon_1024.jpg" alt="미니스 피어싱 구월점" class="hub-avatar">
      <h1>미니스 피어싱 구월점</h1>
      <p>구월동 로데오거리 큰 올리브영 맞은편 · 매일 11:00 ~ 22:00</p>
    </div>

    <div class="hub-tip">
      💎 시술 후 <strong>받으신 부위 이름(예: 이너컨츠·귓바퀴·배꼽) + 사진 2장</strong>으로<br>네이버 리뷰를 남겨주시면 매장에 정말 큰 힘이 됩니다!
    </div>

    <a href="https://map.naver.com/v5/search/%EB%AF%B8%EB%8B%88%EC%8A%A4%20%ED%94%BC%EC%96%B4%EC%8B%B1%20%EA%B5%AC%EC%9B%94%EC%A0%90" target="_blank" rel="noopener noreferrer" class="hub-btn naver">
      <div class="hub-icon"><i class="fa-solid fa-star"></i></div>
      <div class="hub-txt">
        <strong>네이버 영수증 · 사진 리뷰 남기기</strong>
        <span>네이버 플레이스 저장 &amp; 포토 리뷰 바로가기</span>
      </div>
    </a>

    <a href="/?openChat=1" class="hub-btn primary">
      <div class="hub-icon"><i class="fa-solid fa-robot"></i></div>
      <div class="hub-txt">
        <strong>24시간 AI 관리법 · 붓기 · 가격 상담</strong>
        <span>시술 후 궁금한 점을 언제든 1초 만에 물어보세요</span>
      </div>
    </a>

    <a href="/aftercare.html" class="hub-btn">
      <div class="hub-icon"><i class="fa-solid fa-heart-pulse"></i></div>
      <div class="hub-txt">
        <strong>피어싱 관리법 · 염증/살튀 예방 가이드</strong>
        <span>샤워·드라이어 건조·교체 시기 핵심 수칙</span>
      </div>
    </a>

    <a href="https://www.instagram.com/guwall.minis/" target="_blank" rel="noopener noreferrer" class="hub-btn">
      <div class="hub-icon"><i class="fa-brands fa-instagram"></i></div>
      <div class="hub-txt">
        <strong>인스타그램 @guwall.minis</strong>
        <span>최신 귀테리어 릴스 · 시술 포트폴리오 보기</span>
      </div>
    </a>

    <a href="/" class="hub-btn">
      <div class="hub-icon"><i class="fa-solid fa-gem"></i></div>
      <div class="hub-txt">
        <strong>공식 홈페이지 &amp; 시술 가이드</strong>
        <span>부위별 통증·회복기간 인터랙티브 귀맵</span>
      </div>
    </a>

    <a href="tel:0507-1339-5187" class="hub-btn">
      <div class="hub-icon"><i class="fa-solid fa-phone"></i></div>
      <div class="hub-txt">
        <strong>매장 전화 연결 (0507-1339-5187)</strong>
        <span>인천 남동구 성말로 10 효명프라자 1층 111호</span>
      </div>
    </a>

    <div class="hub-lang" style="flex-wrap:wrap;">
      <a href="/en-incheon-piercing.html">🇺🇸 EN</a>
      <a href="/ja-incheon-piercing.html">🇯🇵 日本語</a>
      <a href="/ru-incheon-piercing.html">🇷🇺 RU</a>
      <a href="/ar-incheon-piercing.html">🇸🇦 العربية</a>
      <a href="/zh-incheon-piercing.html">🇨🇳 中文</a>
      <a href="https://www.google.com/maps/search/?api=1&amp;query=Minis+Piercing+Guwol+Incheon" target="_blank" rel="noopener noreferrer">🗺️ Google Maps</a>
    </div>

    <div class="hub-foot">
      &copy; 2026 미니스 피어싱 구월점 · minisguwall.shop
    </div>
  </main>
  <script>
    (function() {{
      if (window.location.protocol === 'file:' || window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') return;
      try {{
        fetch('https://161.33.208.191.sslip.io/api/analytics/visit', {{
          method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ path: window.location.pathname || '/qr.html', referrer: document.referrer || '' }}),
          keepalive: true
        }}).catch(function() {{}});
      }} catch (_) {{}}
    }})();
  </script>
</body>
</html>
"""
    with open("qr.html", "w", encoding="utf-8") as f:
        f.write(qr_html)
    print("Generated store counter QR link hub: qr.html")


def build_sitemap(today_iso):
    urls = [
        {"loc": f"{SITE_URL}/", "changefreq": "daily", "priority": "1.0"},
        {"loc": f"{SITE_URL}/ear-piercing.html", "changefreq": "weekly", "priority": "0.9"},
        {"loc": f"{SITE_URL}/body-piercing.html", "changefreq": "weekly", "priority": "0.9"},
        {"loc": f"{SITE_URL}/face-piercing.html", "changefreq": "weekly", "priority": "0.9"},
        {"loc": f"{SITE_URL}/aftercare.html", "changefreq": "monthly", "priority": "0.8"},
        {"loc": f"{SITE_URL}/price.html", "changefreq": "weekly", "priority": "0.9"},
        {"loc": f"{SITE_URL}/en-incheon-piercing.html", "changefreq": "weekly", "priority": "0.8"},
        {"loc": f"{SITE_URL}/ja-incheon-piercing.html", "changefreq": "weekly", "priority": "0.8"},
        {"loc": f"{SITE_URL}/ru-incheon-piercing.html", "changefreq": "weekly", "priority": "0.8"},
        {"loc": f"{SITE_URL}/ar-incheon-piercing.html", "changefreq": "weekly", "priority": "0.8"},
        {"loc": f"{SITE_URL}/zh-incheon-piercing.html", "changefreq": "weekly", "priority": "0.8"},
        {"loc": f"{SITE_URL}/qr.html", "changefreq": "monthly", "priority": "0.6"},
    ]
    entries = []
    for u in urls:
        entries.append(
            f"""  <url>
    <loc>{u['loc']}</loc>
    <lastmod>{today_iso}</lastmod>
    <changefreq>{u['changefreq']}</changefreq>
    <priority>{u['priority']}</priority>
  </url>"""
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(xml)
    print(f"Updated sitemap.xml with {len(urls)} URLs (lastmod={today_iso})")


def build_rss(synced_posts):
    now_rfc = format_datetime(datetime.now(KST))
    cat_page_map = {
        "ear": "/ear-piercing.html",
        "body": "/body-piercing.html",
        "face": "/face-piercing.html",
    }

    items_xml = []
    for p in synced_posts[:20]:
        post_id = str(p.get("id", ""))
        cat = p.get("category", "ear")
        page_path = cat_page_map.get(cat, "/ear-piercing.html")
        item_link = f"{SITE_URL}{page_path}#{post_id}"
        title = html.escape(extract_rss_title(p))
        desc_obj = p.get("description", {})
        ko_desc = desc_obj.get("ko", "") if isinstance(desc_obj, dict) else str(desc_obj)
        desc = html.escape(clean_caption_snippet(ko_desc, 260))
        pub_dt = parse_timestamp(p.get("timestamp"))
        pub_rfc = format_datetime(pub_dt)
        img_rel = p.get("image", "")
        img_path_local = img_rel if (img_rel and os.path.exists(img_rel)) else os.path.join("images", "post_13.webp")
        img_url = f"{SITE_URL}/{img_rel}" if img_rel else f"{SITE_URL}/images/post_13.webp"
        img_bytes = os.path.getsize(img_path_local) if os.path.exists(img_path_local) else 1

        items_xml.append(
            f"""    <item>
      <title>{title}</title>
      <link>{html.escape(item_link)}</link>
      <description>{desc}</description>
      <pubDate>{pub_rfc}</pubDate>
      <guid isPermaLink="true">{html.escape(item_link)}</guid>
      <enclosure url="{html.escape(img_url)}" type="image/webp" length="{img_bytes}" />
    </item>"""
        )

    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>미니스 피어싱 구월점 — 인천 구월동 피어싱 &amp; 귀테리어 포트폴리오</title>
    <link>{SITE_URL}/</link>
    <atom:link href="{SITE_URL}/rss.xml" rel="self" type="application/rss+xml" />
    <description>인천 구월동 로데오거리 피어싱 전문샵 미니스 피어싱 구월점의 최신 귀테리어, 배꼽·입술·사선 피어싱 시술 포트폴리오 및 관리 가이드입니다.</description>
    <language>ko</language>
    <pubDate>{now_rfc}</pubDate>
    <lastBuildDate>{now_rfc}</lastBuildDate>
{chr(10).join(items_xml)}
  </channel>
</rss>
"""
    with open("rss.xml", "w", encoding="utf-8") as f:
        f.write(rss_xml)
    print(f"Updated rss.xml with {len(items_xml)} recent portfolio items")


def build_all_seo():
    synced_posts = load_synced_posts()
    today_iso = datetime.now(KST).strftime("%Y-%m-%d")

    for page in SEO_PAGES:
        html_out = render_seo_page(page, synced_posts, today_iso)
        with open(page["filename"], "w", encoding="utf-8") as f:
            f.write(html_out)
        print(f"Generated SEO landing page: {page['filename']}")

    build_intl_seo_pages(synced_posts, today_iso)
    build_qr_hub_page()
    build_sitemap(today_iso)
    build_rss(synced_posts)


if __name__ == "__main__":
    build_all_seo()
