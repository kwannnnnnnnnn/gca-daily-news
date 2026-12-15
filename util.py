"""공용 헬퍼 — 시간/설정/텍스트정리/URL정규화/언론사판별/HTTP."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse, urlsplit, urlunsplit

import requests
import yaml

KST = timezone(timedelta(hours=9))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def now_kst() -> datetime:
    return datetime.now(KST)


def today_str(dt: "datetime | None" = None) -> str:
    return (dt or now_kst()).strftime("%Y-%m-%d")


def load_config(path: str = "keywords.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_NONWORD_RE = re.compile(r"[^0-9a-z가-힣]+")
# 구글뉴스가 제목 끝에 붙이는 " - 언론사" 꼬리
_PRESS_SUFFIX_RE = re.compile(r"\s*[-|—·]\s*[^-|—·]{1,25}$")


def strip_html(s: str) -> str:
    if not s:
        return ""
    s = _TAG_RE.sub("", s)
    s = html.unescape(s)
    return _WS_RE.sub(" ", s).strip()


# 구글이 제목에 덧붙이는 메뉴·분류 꼬리('… - 보도자료 | 기사', '… > 뉴스')
_TITLE_TAIL_RE = re.compile(
    r"\s*(?:[-|>]\s*(?:보도자료\s*\|\s*기사|뉴스 및 통계|보도자료|기사|뉴스)|\|)\s*$")


def split_google_title(title: str):
    """'제목 - 언론사' -> (제목, 언론사). 못 나누면 (원본, '')."""
    t = strip_html(title)
    head, src = _split_press(t)
    for _ in range(2):
        head2 = _TITLE_TAIL_RE.sub("", head)
        if head2 == head or len(head2) < 6:
            break
        head = head2
    return head, src


def _split_press(t: str):
    if " - " in t:
        head, tail = t.rsplit(" - ", 1)
        if 0 < len(tail) <= 25 and len(head) >= 4:
            return head.strip(), tail.strip()
    return t, ""


def normalize_title(t: str) -> str:
    """중복판정용 제목 정규화: 소문자화 + 언론사꼬리 제거 + 기호제거."""
    t = strip_html(t).lower()
    t2 = _PRESS_SUFFIX_RE.sub("", t)
    if len(t2) >= 6:
        t = t2
    return _NONWORD_RE.sub("", t)


def normalize_url(u: str) -> str:
    if not u:
        return ""
    try:
        p = urlsplit(u.strip())
        host = (p.hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        path = p.path.rstrip("/")
        return urlunsplit(((p.scheme or "https"), host, path, "", ""))
    except Exception:
        return u.strip()


def domain_of(u: str) -> str:
    try:
        host = (urlparse(u).hostname or "").lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


PRESS_BY_DOMAIN = {
    "yna.co.kr": "연합뉴스", "yonhapnewstv.co.kr": "연합뉴스TV",
    "newsis.com": "뉴시스", "news1.kr": "뉴스1", "newspim.com": "뉴스핌",
    "chosun.com": "조선일보", "biz.chosun.com": "조선비즈",
    "joongang.co.kr": "중앙일보", "donga.com": "동아일보",
    "hani.co.kr": "한겨레", "khan.co.kr": "경향신문",
    "hankyung.com": "한국경제", "mk.co.kr": "매일경제",
    "sedaily.com": "서울경제", "asiae.co.kr": "아시아경제",
    "edaily.co.kr": "이데일리", "fnnews.com": "파이낸셜뉴스",
    "mt.co.kr": "머니투데이", "moneys.co.kr": "머니S",
    "etnews.com": "전자신문", "zdnet.co.kr": "지디넷코리아",
    "inews24.com": "아이뉴스24", "dt.co.kr": "디지털타임스",
    "kmib.co.kr": "국민일보", "seoul.co.kr": "서울신문",
    "munhwa.com": "문화일보", "segye.com": "세계일보",
    "hankookilbo.com": "한국일보", "kukinews.com": "쿠키뉴스",
    "ohmynews.com": "오마이뉴스", "pressian.com": "프레시안",
    "nocutnews.co.kr": "노컷뉴스", "ytn.co.kr": "YTN",
    "imbc.com": "MBC", "kbs.co.kr": "KBS", "news.sbs.co.kr": "SBS",
    "sbs.co.kr": "SBS", "jtbc.co.kr": "JTBC", "tvchosun.com": "TV조선",
    "heraldcorp.com": "헤럴드경제", "ajunews.com": "아주경제",
    "wowtv.co.kr": "한국경제TV", "thebell.co.kr": "더벨",
    "kyeonggi.com": "경기일보", "kihoilbo.co.kr": "기호일보",
    "joongboo.com": "중부일보", "kgnews.co.kr": "경기신문",
    "incheonilbo.com": "인천일보", "kgdm.co.kr": "경기도민일보",
    "gukjenews.com": "국제뉴스", "newscj.com": "천지일보",
    "consumernews.co.kr": "소비자가만드는신문", "news2day.co.kr": "뉴스투데이",
    "kpinews.kr": "KPI뉴스", "tf.co.kr": "더팩트", "sidae.com": "시대일보",
    "newstnt.com": "뉴스티앤티", "newstomato.com": "뉴스토마토",
    "epnc.co.kr": "테크월드", "ccdailynews.com": "충청일보", "ccdn.co.kr": "충청일보",
    "wooriilbo.com": "우리일보", "news.nate.com": "네이트", "nate.com": "네이트",
    "sisajournal.com": "시사저널", "kyeongin.com": "경인일보",
    "ekgib.com": "경기일보",
    "breaknews.com": "브레이크뉴스", "etoday.co.kr": "이투데이", "viva100.com": "브릿지경제",
    "metroseoul.co.kr": "메트로신문", "dailian.co.kr": "데일리안", "betanews.net": "베타뉴스",
    "sentv.co.kr": "서울경제TV", "naeil.com": "내일신문", "ddaily.co.kr": "디지털데일리",
    "wikitree.co.kr": "위키트리", "sportsseoul.com": "스포츠서울", "mtn.co.kr": "MTN뉴스",
    "hbnpress.com": "HBN뉴스", "asiatime.co.kr": "아시아타임즈", "dealsite.co.kr": "딜사이트",
    "newdaily.co.kr": "뉴데일리", "xportsnews.com": "엑스포츠뉴스",
    "sportschosun.com": "스포츠조선", "platum.kr": "플래텀", "dizzo.com": "디지틀조선일보",
    "sportsworldi.com": "스포츠월드", "imaeil.com": "매일신문", "jasm.co.kr": "중부일보",
    "kyongbuk.co.kr": "경북일보", "kbmaeil.com": "경북매일", "koreaittimes.com": "Korea IT Times",
    "dailyesports.com": "데일리e스포츠", "itbiznews.com": "IT비즈뉴스", "kpenews.com": "한국정경신문",
    "digitaltoday.co.kr": "디지털투데이", "popcornnews.net": "팝콘뉴스", "getnews.co.kr": "글로벌경제신문",
    "daum.net": "다음뉴스", "fntoday.co.kr": "파이낸스투데이", "bbsi.co.kr": "BBS불교방송",
    "thisisgame.com": "디스이즈게임", "inven.co.kr": "인벤",
    "gamemeca.com": "게임메카", "ruliweb.com": "루리웹",
    "aitimes.com": "AI타임스", "bloter.net": "블로터",
    "veritas-a.com": "베리타스알파", "goodkyung.com": "굿모닝경기",
}


def press_name(u: str, fallback: str = "") -> str:
    d = domain_of(u)
    if not d:
        return fallback
    if d in PRESS_BY_DOMAIN:
        return PRESS_BY_DOMAIN[d]
    for dom, name in PRESS_BY_DOMAIN.items():
        if d == dom or d.endswith("." + dom):
            return name
    return fallback or d


_SPACE_RE = re.compile(r"[\s·ㆍ,'\"“”‘’()\[\]]+")
_AGG_HOSTS = ("news.google.com", "news.naver.com", "n.news.naver.com")


_DOMAINISH_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]*\.[a-z]{2,}$", re.I)


def _is_agg(d: str) -> bool:
    return any(d == h or d.endswith("." + h) for h in _AGG_HOSTS)


def press_display(name: str, url: str = "") -> str:
    """화면에 쓸 매체명. 같은 매체가 경로마다 다르게 들어오는 걸 한 이름으로 모은다.

    - 네이버: 원문 URL → 도메인 매핑('yna.co.kr' → '연합뉴스')
    - 구글: 표시명을 주지만 '소비자가 만드는 신문'처럼 띄어쓰기가 있거나,
      아예 한글명 대신 도메인('yna.co.kr')을 주기도 한다 → 도메인이면 매핑으로 환원.
    """
    d = domain_of(url)
    if d and not _is_agg(d):
        n = press_name(url, fallback="")
        if n and n != d:
            return n
    nm = (name or "").strip()
    if nm and _DOMAINISH_RE.match(nm):
        nm = press_name("https://" + nm, fallback=nm)
    alias = NAME_ALIASES.get(_SPACE_RE.sub("", nm).lower())
    return alias or nm or (d if d and not _is_agg(d) else "")


# 구글이 한글 매체명 대신 영문 표기를 주는 곳 — 같은 매체가 둘로 세어지는 걸 막는다.
# 키는 공백·기호를 지우고 소문자로 만든 형태.
NAME_ALIASES = {
    "ohmynews": "오마이뉴스", "yonhapnews": "연합뉴스",
    "yonhapnewsagency": "연합뉴스", "newsis": "뉴시스",
    "hankyoreh": "한겨레", "thehankyoreh": "한겨레",
    "chosunbiz": "조선비즈", "kbsnews": "KBS", "sbsnews": "SBS",
    "mbcnews": "MBC", "ytnnews": "YTN", "platum": "플래텀",
    "edaily": "이데일리", "newspim": "뉴스핌", "pressian": "프레시안",
    "nocutnews": "노컷뉴스", "aitimes": "AI타임스",
}


def is_domainish(name: str) -> bool:
    """'metroseoul.co.kr'처럼 매체명 자리에 도메인이 들어온 경우."""
    return bool(name and _DOMAINISH_RE.match(name.strip()))


def press_key(name: str, url: str = "") -> str:
    """매체 동일성 판정 키 — 표시명에서 공백·따옴표를 지워 한 매체가 두 번 세어지지 않게."""
    return _SPACE_RE.sub("", press_display(name, url)).lower()


def parse_dt(s: str):
    """RFC822(네이버 pubDate·RSS pubDate) -> KST aware datetime 또는 None."""
    if not s:
        return None
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST)
    except Exception:
        return None


def http_get(url: str, params: dict = None, headers: dict = None, timeout: int = 15):
    h = {"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"}
    if headers:
        h.update(headers)
    try:
        r = requests.get(url, params=params, headers=h, timeout=timeout)
        r.raise_for_status()
        return r
    except Exception as e:
        print(f"  [http_get] 실패 {url} :: {e}")
        return None


def humanize_ago(dt, ref=None) -> str:
    if not dt:
        return ""
    ref = ref or now_kst()
    sec = (ref - dt).total_seconds()
    if sec < 0:
        return "방금"
    if sec < 3600:
        return f"{int(sec // 60)}분 전"
    if sec < 86400:
        return f"{int(sec // 3600)}시간 전"
    return f"{int(sec // 86400)}일 전"
