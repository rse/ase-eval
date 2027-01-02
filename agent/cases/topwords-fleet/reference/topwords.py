import collections
import re
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as file:
        words = re.findall(r"\w+(?:['\u2019]\w+)*", file.read().lower())
except OSError as err:
    sys.exit(f"topwords: {err}")
for word, number in collections.Counter(words).most_common(10):
    print(word, number)
