"""Coding tasks graded by hidden tests run inside the sandbox, not by a model's opinion.

`reference` is a known-good solution: CI runs every hidden test against it, and against an empty
workspace, so a broken grader cannot quietly score the model wrong.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Task:
    name: str
    prompt: str
    test: str
    reference: dict[str, str]
    setup: dict[str, str] = field(default_factory=dict)  # files present before the agents start


def module(path, *names):
    """The first lines of a hidden test: load the file the task asked for."""
    stem = path.rsplit("/", 1)[-1][:-3]
    folder = path.rsplit("/", 1)[0] if "/" in path else "."
    return f"import sys\n\nsys.path.insert(0, {folder!r})\nfrom {stem} import {', '.join(names)}  # noqa\n\n"


TASKS = [
    Task(
        "fizzbuzz",
        "Create app/fizzbuzz.py with a function fizzbuzz(i) returning 'Fizz', 'Buzz', 'FizzBuzz' or i, "
        "and print the values for 1 to 15 when run as a script.",
        module("app/fizzbuzz.py", "fizzbuzz")
        + "def test():\n    assert [fizzbuzz(i) for i in (1, 3, 5, 15, 30, 7)] == "
        "[1, 'Fizz', 'Buzz', 'FizzBuzz', 'FizzBuzz', 7]\n",
        {"app/fizzbuzz.py": "def fizzbuzz(i):\n    return 'FizzBuzz' if i % 15 == 0 else 'Fizz' if i % 3 == 0 "
                            "else 'Buzz' if i % 5 == 0 else i\n"},
    ),
    Task(
        "roman",
        "Write roman.py with to_roman(n) and from_roman(s) for numbers 1 to 3999. Both raise ValueError on "
        "invalid input, including non-canonical numerals such as 'IIII'.",
        module("roman.py", "to_roman", "from_roman")
        + "import pytest\n\ndef test_round_trip():\n    assert all(from_roman(to_roman(n)) == n for n in range(1, 4000))\n"
        "    assert to_roman(1994) == 'MCMXCIV'\n\n"
        "@pytest.mark.parametrize('call,arg', [(to_roman, 0), (to_roman, 4000), (from_roman, 'IIII'), (from_roman, 'ABC'), (from_roman, '')])\n"
        "def test_invalid(call, arg):\n    with pytest.raises(ValueError):\n        call(arg)\n",
        {"roman.py": "T = [(1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')]\n"
                     "def to_roman(n):\n    if not 1 <= n <= 3999:\n        raise ValueError(n)\n    out = ''\n"
                     "    for v, s in T:\n        while n >= v:\n            out, n = out + s, n - v\n    return out\n"
                     "ALL = {to_roman(n): n for n in range(1, 4000)}\n"
                     "def from_roman(s):\n    if s not in ALL:\n        raise ValueError(s)\n    return ALL[s]\n"},
    ),
    Task(
        "brackets",
        "Write brackets.py with is_balanced(text) returning True if (), [] and {} are correctly nested. "
        "Other characters are ignored.",
        module("brackets.py", "is_balanced")
        + "def test():\n    assert all(map(is_balanced, ['', '()', '{[()]}', 'f(a[0], {1})']))\n"
        "    assert not any(map(is_balanced, ['(', ')', '(]', '([)]', '}{']))\n",
        {"brackets.py": "def is_balanced(text):\n    stack, pairs = [], {')': '(', ']': '[', '}': '{'}\n"
                        "    for c in text:\n        if c in '([{':\n            stack.append(c)\n"
                        "        elif c in pairs and (not stack or stack.pop() != pairs[c]):\n            return False\n"
                        "    return not stack\n"},
    ),
    Task(
        "merge_intervals",
        "Write intervals.py with merge(intervals) that merges overlapping or touching [start, end] pairs and "
        "returns them sorted, without changing the input list.",
        module("intervals.py", "merge")
        + "def test():\n    data = [[5, 7], [1, 3], [2, 4], [7, 8]]\n"
        "    assert [list(x) for x in merge(data)] == [[1, 4], [5, 8]]\n"
        "    assert data == [[5, 7], [1, 3], [2, 4], [7, 8]]\n    assert merge([]) == []\n",
        {"intervals.py": "def merge(intervals):\n    out = []\n    for a, b in sorted(intervals):\n"
                         "        if out and a <= out[-1][1]:\n            out[-1][1] = max(out[-1][1], b)\n"
                         "        else:\n            out.append([a, b])\n    return out\n"},
    ),
    Task(
        "flatten_json",
        "Write flatten.py with flatten(obj) turning nested dicts and lists into one dict with dotted keys, "
        "for example {'a': {'b': [1]}} becomes {'a.b.0': 1}. Empty dicts and lists are kept as values.",
        module("flatten.py", "flatten")
        + "def test():\n    assert flatten({'a': {'b': [1, {'c': 2}]}, 'd': None}) == {'a.b.0': 1, 'a.b.1.c': 2, 'd': None}\n"
        "    assert flatten({'e': {}, 'f': []}) == {'e': {}, 'f': []}\n    assert flatten({}) == {}\n",
        {"flatten.py": "def flatten(obj, prefix=''):\n    out = {}\n"
                       "    items = obj.items() if isinstance(obj, dict) else enumerate(obj)\n"
                       "    for k, v in items:\n        key = f'{prefix}{k}'\n"
                       "        if isinstance(v, (dict, list)) and v:\n            out.update(flatten(v, key + '.'))\n"
                       "        else:\n            out[key] = v\n    return out\n"},
    ),
    Task(
        "lru_cache",
        "Write lru.py with a class LRUCache(capacity) with get(key) returning -1 if missing and put(key, value). "
        "Both count as using the key; the least recently used key is evicted when full.",
        module("lru.py", "LRUCache")
        + "def test():\n    c = LRUCache(2)\n    c.put(1, 1)\n    c.put(2, 2)\n    assert c.get(1) == 1\n"
        "    c.put(3, 3)\n    assert c.get(2) == -1 and c.get(3) == 3\n    c.put(1, 10)\n    c.put(4, 4)\n"
        "    assert c.get(3) == -1 and c.get(1) == 10\n",
        {"lru.py": "class LRUCache:\n    def __init__(self, capacity):\n        self.cap, self.d = capacity, {}\n"
                   "    def get(self, key):\n        if key not in self.d:\n            return -1\n"
                   "        self.d[key] = self.d.pop(key)\n        return self.d[key]\n"
                   "    def put(self, key, value):\n        self.d.pop(key, None)\n        self.d[key] = value\n"
                   "        if len(self.d) > self.cap:\n            del self.d[next(iter(self.d))]\n"},
    ),
    Task(
        "word_count_cli",
        "Write wc.py, a command line tool: `python3 wc.py FILE` prints the 3 most common words in the file, "
        "case-insensitive, one per line as 'word count', most common first, ties in alphabetical order.",
        "import subprocess\n\ndef test(tmp_path):\n    f = tmp_path / 'in.txt'\n"
        "    f.write_text('b a B c, a. b! d d')\n"
        "    out = subprocess.run(['python3', 'wc.py', str(f)], capture_output=True, text=True, check=True).stdout\n"
        "    assert out.split('\\n')[:3] == ['b 3', 'a 2', 'd 2']\n",
        {"wc.py": "import collections, re, sys\n"
                  "words = re.findall(r'[a-z0-9]+', open(sys.argv[1]).read().lower())\n"
                  "for w, n in sorted(collections.Counter(words).items(), key=lambda x: (-x[1], x[0]))[:3]:\n"
                  "    print(w, n)\n"},
    ),
    Task(
        "csv_report",
        "sales.csv has columns product,quantity,price. Write report.py with revenue_by_product(path) returning "
        "a dict of product to total revenue (quantity times price).",
        module("report.py", "revenue_by_product")
        + "def test():\n    r = revenue_by_product('sales.csv')\n"
        "    assert {k: round(v, 2) for k, v in r.items()} == {'pen': 7.5, 'book, hard': 30.0, 'ink': 4.0}\n",
        {"report.py": "import csv\n\ndef revenue_by_product(path):\n    out = {}\n"
                      "    with open(path, newline='') as f:\n        for r in csv.DictReader(f):\n"
                      "            out[r['product']] = out.get(r['product'], 0) + int(r['quantity']) * float(r['price'])\n"
                      "    return out\n"},
        {"sales.csv": 'product,quantity,price\npen,3,1.5\n"book, hard",2,15\nink,1,4\npen,2,1.5\n'},
    ),
    Task(
        "fix_bug",
        "stats.py has a bug: median() gives wrong answers for some inputs. Fix it. It must not modify the "
        "caller's list and must raise ValueError for an empty list.",
        module("stats.py", "median")
        + "import pytest\n\ndef test():\n    data = [3, 1, 2]\n    assert median(data) == 2 and data == [3, 1, 2]\n"
        "    assert median([4, 1, 3, 2]) == 2.5\n    with pytest.raises(ValueError):\n        median([])\n",
        {"stats.py": "def median(values):\n    if not values:\n        raise ValueError('empty')\n"
                     "    s = sorted(values)\n    m = len(s) // 2\n"
                     "    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2\n"},
        {"stats.py": "def median(values):\n    values.sort()\n    return values[len(values) // 2]\n"},
    ),
    Task(
        "flask_todo",
        "Write app.py with a Flask app named `app` keeping todos in memory. POST /todos {'title': ...} returns "
        "201 and {'id', 'title', 'done': false}; a missing or empty title returns 400. GET /todos returns the "
        "list. DELETE /todos/<id> returns 204, or 404 if unknown.",
        module("app.py", "app")
        + "def test():\n    c = app.test_client()\n    r = c.post('/todos', json={'title': 'x'})\n"
        "    assert r.status_code == 201 and r.get_json()['done'] is False\n    i = r.get_json()['id']\n"
        "    assert c.post('/todos', json={'title': ''}).status_code == 400\n"
        "    assert c.post('/todos', json={}).status_code == 400\n"
        "    assert [t['title'] for t in c.get('/todos').get_json()] == ['x']\n"
        "    assert c.delete(f'/todos/{i}').status_code == 204\n    assert c.delete(f'/todos/{i}').status_code == 404\n",
        {"app.py": "from flask import Flask, jsonify, request\napp = Flask(__name__)\ntodos, ids = {}, iter(range(1, 10**9))\n"
                   "@app.post('/todos')\ndef add():\n    title = (request.get_json(silent=True) or {}).get('title')\n"
                   "    if not title:\n        return {'error': 'title'}, 400\n    i = next(ids)\n"
                   "    todos[i] = {'id': i, 'title': title, 'done': False}\n    return todos[i], 201\n"
                   "@app.get('/todos')\ndef all_():\n    return jsonify(list(todos.values()))\n"
                   "@app.delete('/todos/<int:i>')\ndef rm(i):\n    return ('', 204) if todos.pop(i, None) else ('', 404)\n"},
    ),
]
