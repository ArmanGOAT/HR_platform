"""Stack Exchange API: number of Stack Overflow questions per year per tag (filter=total, anonymous quota 300/day:
25 tags x 9 years + 9 totals = 234 calls, cached after the first run). Rows: yearly count and the tag's share of all questions."""
import datetime
import time

from common import cached, get_json

TAGS = {"Git": "git", "JavaScript": "javascript", "CSS": "css", "HTML": "html", "PostgreSQL": "postgresql",
        "SQL": "sql", "PHP": "php", "React": "reactjs", "Python": "python", "MySQL": "mysql", "Java": "java",
        "Docker": "docker", "Linux": "linux", "Android": "android", "iOS": "ios", "Vue.js": "vue.js",
        "Node.js": "node.js", "TypeScript": "typescript", "Laravel": "laravel", "C#": "c#", "Angular": "angular",
        "Flutter": "flutter", "Django": "django", ".NET": ".net", "MongoDB": "mongodb"}
YEARS = range(2018, 2027)


def count(year, tag=None):
    ts = lambda y: int(datetime.datetime(y, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    params = {"site": "stackoverflow", "filter": "total", "fromdate": ts(year), "todate": ts(year + 1) - 1}
    if tag:
        params["tagged"] = tag
    time.sleep(0.3)
    return get_json("https://api.stackexchange.com/2.3/questions", **params)["total"]


def fetch():
    out = {"all": {str(y): count(y) for y in YEARS}}
    for skill, tag in TAGS.items():
        out[skill] = {str(y): count(y, tag) for y in YEARS}
    return out


def rows():
    data = cached("stackexchange", fetch)
    return [("stackexchange", f"so_share:{skill}", y, n / data["all"][y])
            for skill, by_year in data.items() if skill != "all" for y, n in by_year.items()]
