from subbridge.job import Job
from subbridge.settings import Settings
from subbridge.srt import Cue, read_srt, write_srt
from subbridge.translate.engine import Translator
from subbridge.translate.prompt import parse_lines, system_prompt, user_prompt, QUOTE_RE


def make_job(tmp_path, n=6):
    job = Job.create(tmp_path, "test video", "file.mp4")
    write_srt(job.source_srt, [Cue(i, i + 1, f"line {i}") for i in range(1, n + 1)])
    job.target_lang = "fa"
    job.save()
    return job


def test_parse_lines_ignores_noise():
    text = "```\nSure!\n1|سلام\n2 | دنیا\n3|\nnot a line\n10|ده\n```"
    assert parse_lines(text) == {1: "سلام", 2: "دنیا", 3: "", 10: "ده"}


def test_prompts_contain_rules_and_lines():
    sp = system_prompt("fa", ["machine learning → یادگیری ماشین"], True)
    assert "Persian" in sp and "یادگیری ماشین" in sp and "⟦Q:" in sp
    up = user_prompt([(5, "hi\nthere")], [(4, "prev", "قبلی")], "Title")
    assert "5|hi there" in up and "4|prev  =>  قبلی" in up


def test_manual_roundtrip_and_quotes(tmp_path):
    s = Settings(protect_quotes=True)
    job = make_job(tmp_path)
    tr = Translator(job, s)
    parts = tr.manual_parts()
    assert len(parts) == 1 and "1|line 1" in parts[0]
    n, miss = tr.import_manual("1|یک\n2|⟦Q:Art. 1⟧\n3|گفت: ⟦Q:Art. 1⟧\n4|چهار")
    assert n == 4 and miss == [5, 6]
    tr.import_manual("5|پنج\n6|⟦Q:?⟧")
    assert job.state == "quotes"
    qs = job.quote_objs()
    assert [(q.ref, q.lines) for q in qs] == [("Art. 1", [2, 3]), ("?", [6])]
    # user gives the official text for the first one
    job.quotes[0]["official"] = "تمام افراد بشر آزاد به دنیا می‌آیند و از لحاظ حیثیت و حقوق با هم برابرند"
    prompts = tr.quote_prompts()
    assert len(prompts) == 1 and "آزاد به دنیا" in prompts[0][1] and "2|SOURCE: line 2" in prompts[0][1]
    tr.import_quote_answer("2|«تمام افراد بشر آزاد به دنیا می‌آیند\n3|گفت: و از لحاظ حیثیت و حقوق با هم برابرند»\n9|ignored")
    assert job.state == "quotes"            # the "?" passage still has no official text
    tr.leave_quotes_as_is()
    assert job.state == "translated"
    out = read_srt(job.target_srt)
    assert [c.text for c in out] == ["یک", "«تمام افراد بشر آزاد به دنیا می‌آیند", "گفت: و از لحاظ حیثیت و حقوق با هم برابرند»", "چهار", "پنج", "…"]
    assert not any(QUOTE_RE.search(c.text) for c in out)


def test_api_mode_with_fake_provider(tmp_path, monkeypatch):
    from subbridge.translate import engine
    calls = []

    def fake_complete(provider, key, model, system, user, base=""):
        calls.append(user)
        nums = [int(l.split("|")[0]) for l in user.splitlines()[user.splitlines().index("Translate these lines:") + 1:]]
        return "\n".join(f"{n}|ترجمه {n}" for n in nums if n != 3 or len(calls) > 1)

    monkeypatch.setattr(engine.api, "complete", fake_complete)
    s = Settings(provider="openai", batch_lines=20)
    monkeypatch.setattr(Settings, "get_api_key", lambda self: "k")
    job = make_job(tmp_path, 45)
    Translator(job, s).run_api()
    assert job.state == "translated"
    assert len(calls) == 4          # 3 batches + 1 retry for the line the "model" skipped
    assert read_srt(job.target_srt)[2].text == "ترجمه 3"
