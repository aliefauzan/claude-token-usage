"""aggregate.py against hand-made transcripts: days, sessions, messages and
durations the way /stats counts them.

Run: python3 -m unittest discover -s tests -p 'test_*.py'
"""
import json, os, subprocess, sys, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "aggregate.py")


def line(kind, ts, **extra):
    row = {"type": kind, "timestamp": ts, "sessionId": "s"}
    row.update(extra)
    return json.dumps(row)


def reply(ts, msg_id, out=10):
    return line("assistant", ts, message={
        "id": msg_id, "model": "claude-opus-5-5", "content": [],
        "usage": {"input_tokens": 1, "output_tokens": out,
                  "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}})


def run(transcripts, stats=None, tz="Asia/Makassar"):
    """Runs aggregate.py over {name: [lines]} in a temp folder, in `tz`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "projects", "-p")
        os.makedirs(root)
        for name, rows in transcripts.items():
            path = os.path.join(root, name + ".jsonl")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write("\n".join(rows) + "\n")
        stats_path = os.path.join(tmp, "stats-cache.json")
        with open(stats_path, "w") as fh:
            json.dump(stats or {"lastComputedDate": "2000-01-01"}, fh)
        env = dict(os.environ, TZ=tz,
                   TOKEN_USAGE_ROOT=os.path.join(tmp, "projects"),
                   TOKEN_USAGE_STATS=stats_path,
                   TOKEN_USAGE_CACHE=os.path.join(tmp, "cache.json"))
        out = subprocess.run([sys.executable, "-I", SCRIPT], env=env,
                             capture_output=True, text=True, check=True)
        return json.loads(out.stdout)


class DayTest(unittest.TestCase):
    def test_session_is_filed_under_its_utc_start_day_as_stats_does(self):
        # 01:30 on 26 Nov in UTC+8 is still 25 Nov in UTC.
        data = run({"a": [line("user", "2026-11-25T17:30:00Z", message={"content": "hi"}),
                          reply("2026-11-25T17:31:00Z", "m1")]})
        self.assertIn("2026-11-25", data["days"])
        self.assertNotIn("2026-11-26", data["days"])
        self.assertEqual(data["days"]["2026-11-25"]["sess"], 1)

    def test_start_hour_stays_local(self):
        data = run({"a": [line("user", "2026-11-25T17:30:00Z", message={"content": "hi"})]})
        self.assertEqual(data["days"]["2026-11-25"]["h"], {"1": 1})

    def test_live_days_join_cache_days_without_a_gap(self):
        stats = {"lastComputedDate": "2026-11-24",
                 "dailyActivity": [{"date": "2026-11-24", "messageCount": 5, "sessionCount": 1}],
                 "dailyModelTokens": [{"date": "2026-11-24", "tokensByModel": {"claude-opus-5-5": 100}}]}
        data = run({"b": [line("user", "2026-11-25T17:30:00Z", message={"content": "hi"})]}, stats)
        self.assertEqual(sorted(data["days"]), ["2026-11-24", "2026-11-25"])


class TokenTest(unittest.TestCase):
    def test_a_reply_saved_as_two_lines_counts_twice_as_stats_does(self):
        data = run({"a": [line("user", "2026-12-02T07:00:00Z", message={"content": "hi"}),
                          reply("2026-12-02T07:00:01Z", "m1"),
                          reply("2026-12-02T07:00:02Z", "m1")]})
        self.assertEqual(data["days"]["2026-12-02"]["t"], [2, 20, 0, 0])

    def test_a_cached_day_takes_the_cache_total_whatever_the_transcripts_hold(self):
        stats = {"lastComputedDate": "2026-12-02",
                 "dailyActivity": [{"date": "2026-12-02", "messageCount": 3, "sessionCount": 1}],
                 "dailyModelTokens": [{"date": "2026-12-02", "tokensByModel": {"claude-opus-5-5": 50}}]}
        data = run({"a": [line("user", "2026-12-02T07:00:00Z", message={"content": "hi"}),
                          reply("2026-12-02T07:00:01Z", "m1", out=9)]}, stats)
        day = data["days"]["2026-12-02"]
        self.assertEqual(sum(day["t"]), 50)
        # Split in the transcripts' proportions: 1 input to 9 output.
        self.assertEqual(day["t"], [5, 45, 0, 0])
        self.assertNotIn("x", day)

    def test_a_chat_still_counts_each_reply_once(self):
        data = run({"a": [line("user", "2026-12-02T07:00:00Z", message={"content": "hi"}),
                          reply("2026-12-02T07:00:01Z", "m1"),
                          reply("2026-12-02T07:00:02Z", "m1")]})
        self.assertEqual(data["chats"][0]["tokens"], 11)


class SessionTest(unittest.TestCase):
    def test_queue_operation_does_not_stretch_a_session(self):
        data = run({"a": [line("queue-operation", "2026-12-02T06:58:43Z"),
                          line("attachment", "2026-12-02T06:58:37Z"),
                          line("user", "2026-12-02T07:00:00Z", message={"content": "hi"}),
                          reply("2026-12-09T05:55:00Z", "m1"),
                          line("queue-operation", "2026-12-11T14:25:08Z")]})
        # 06:58:37 on 2 Dec to 05:55:00 on 9 Dec.
        self.assertEqual(data["meta"]["longestSessionMs"], 600_983_000)

    def test_messages_skip_bookkeeping_lines(self):
        data = run({"a": [line("queue-operation", "2026-12-02T06:58:43Z"),
                          line("api-request", "2026-12-02T06:58:44Z"),
                          line("api-request-shape", "2026-12-02T06:58:44Z"),
                          line("file-history-delta", "2026-12-02T06:58:45Z"),
                          line("user", "2026-12-02T07:00:00Z", message={"content": "hi"}),
                          line("attachment", "2026-12-02T07:00:01Z"),
                          line("system", "2026-12-02T07:00:02Z"),
                          reply("2026-12-02T07:00:03Z", "m1")]})
        self.assertEqual(data["days"]["2026-12-02"]["msgs"], 4)

    def test_subagent_lines_are_not_messages_of_the_day(self):
        data = run({"a": [line("user", "2026-12-02T07:00:00Z", message={"content": "hi"})],
                    "a/subagents/agent-1": [line("user", "2026-12-02T07:01:00Z", isSidechain=True),
                                            reply("2026-12-02T07:02:00Z", "m2")]})
        self.assertEqual(data["days"]["2026-12-02"]["msgs"], 1)
        self.assertEqual(data["days"]["2026-12-02"]["sess"], 1)


if __name__ == "__main__":
    unittest.main()
