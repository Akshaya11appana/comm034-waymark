"""Count a draft once. File and HTTP entry points share the same scanner."""
import math
import re
from collections import Counter
from pathlib import Path
from unicodedata import normalize

STOP = set(Path(__file__).with_name("stopwords.txt").read_text().split())
ITEM = re.compile(r"\d+(?:\.\d+)+|[^\W_]+(?:'[^\W_]+)*|[.!?…。！？]+")
TITLES = {"mrs", "mr", "dr", "ms", "st", "prof"}
PLACES = "bridge orchard mill gate river tower station lock church pond quay".split()


def scan(text):
    clean = normalize("NFC", text).replace("’", "'").casefold()
    words, starts, bins = Counter(), Counter(), Counter()
    size, last = 0, ""
    for hit in ITEM.finditer(clean):
        token = hit[0]
        if not token[0].isalnum():
            if token == "." and last in TITLES:
                continue
            if size:
                bins[size] += 1
            size, last = 0, ""
            continue
        if len(token) > 128:
            raise ValueError("A word exceeds 128 characters.")
        if not size:
            starts[token] += 1
        if token not in STOP:
            words[token] += 1
        last = token
        size += 1
    if size:
        bins[size] += 1
    return dict(words=words, starts=starts, bins=bins)


def rank(counts, limit):
    return sorted(counts.items(), key=lambda p: (-p[1], p[0]))[:limit]


def moments(bins):
    n = sum(bins.values())
    if not n:
        return dict(n=0, total=0, mean=None, median=None, sd=None)
    total = sum(k * c for k, c in bins.items())
    squares = sum(k * k * c for k, c in bins.items())
    def at(index):
        for size, count in sorted(bins.items()):
            if index < count:
                return size
            index -= count
    return dict(n=n, total=total, mean=total / n,
                median=(at((n - 1) // 2) + at(n // 2)) / 2,
                sd=math.sqrt(n * squares - total * total) / n)


def read(filename):
    return scan(Path(filename).read_text(encoding="utf-8-sig"))


def frequent_words(filename):
    return rank(read(filename)["words"], 50)


def sentence_starts(filename):
    return rank(read(filename)["starts"], 30)


def sentence_lengths(filename):
    return moments(read(filename)["bins"])
