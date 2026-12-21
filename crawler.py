import json
import time
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

START_URLS = [
    "https://www.python.org/",
    "https://docs.python.org/3/",
    "https://www.wikipedia.org/"
]

MAX_PAGES = 40
USER_AGENT = "WNSSearchBot/0.1"

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.text = []
        self.links = []
        self.in_title = False
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "title":
            self.in_title = True

        if tag in ("script", "style"):
            self.skip += 1

        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if self.skip:
            return

        if self.in_title:
            self.title += data
        else:
            self.text.append(data.strip())


def allowed(url):
    parsed = urlparse(url)

    if parsed.scheme != "https":
        return False

    robot_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    try:
        robots = RobotFileParser()
        robots.set_url(robot_url)
        robots.read()
        return robots.can_fetch(USER_AGENT, url)
    except Exception:
        return False


queue = deque(START_URLS)
visited = set()
results = []

while queue and len(results) < MAX_PAGES:
    url = queue.popleft()
    url = url.split("#")[0]

    if url in visited:
        continue

    visited.add(url)

    if not allowed(url):
        continue

    try:
        request = Request(
            url,
            headers={"User-Agent": USER_AGENT}
        )

        with urlopen(request, timeout=10) as response:
            if "text/html" not in response.headers.get(
                "Content-Type", ""
            ):
                continue

            html = response.read(500000).decode(
                "utf-8", errors="ignore"
            )

        parser = PageParser()
        parser.feed(html)

        text = " ".join(
            part for part in parser.text if part
        )

        results.append({
            "url": url,
            "title": parser.title.strip() or url,
            "text": text[:5000]
        })

        print("Indexed:", url)

        for link in parser.links:
            new_url = urljoin(url, link)
            parsed = urlparse(new_url)

            if (
                parsed.scheme == "https"
                and parsed.netloc == urlparse(url).netloc
                and new_url not in visited
                and len(queue) < 200
            ):
                queue.append(new_url)

        time.sleep(1)

    except Exception as error:
        print("Error:", url, error)


with open("index.json", "w", encoding="utf-8") as file:
    json.dump(results, file, ensure_ascii=False, indent=2)

print("Indexed pages:", len(results))
