from subbridge.srt import Cue, Segment, Word, cues_from_segments, fmt_ts, parse_srt, parse_ts, split_long_cue, format_srt


def test_ts_roundtrip():
    for s in (0, 1.5, 61.234, 3600 + 59.999):
        assert abs(parse_ts(fmt_ts(s)) - s) < 0.0015


def test_parse_tolerant():
    text = "﻿1\r\n00:00:01,000 --> 00:00:02,500\r\n<i>Hello</i>\r\nworld\r\n\r\n2\r\n00:00:03.000 --> 00:00:04.000\r\nBye\r\n"
    cues = parse_srt(text)
    assert [c.text for c in cues] == ["Hello\nworld", "Bye"]
    assert cues[1].start == 3.0


def test_format_parse_roundtrip():
    cues = [Cue(1, 2, "a"), Cue(2.5, 4, "b c")]
    assert [(c.start, c.end, c.text) for c in parse_srt(format_srt(cues))] == [(1, 2, "a"), (2.5, 4, "b c")]


def test_cues_from_words_breaks_on_sentence_and_length():
    words = []
    t = 0.0
    for w in ("This is the first sentence here. And then a second part that keeps going and going "
              "until it is far longer than any subtitle line should ever be allowed to become.").split():
        words.append(Word(t, t + 0.3, " " + w))
        t += 0.35
    cues = cues_from_segments([Segment(0, t, "", words)])
    assert cues[0].text == "This is the first sentence here."
    assert all(len(c.text) <= 84 + 15 for c in cues)
    assert all(c.end - c.start <= 6.5 for c in cues)
    assert " ".join(c.text for c in cues).split() == [w.word.strip() for w in words]


def test_cues_break_on_pause():
    words = [Word(0, 0.4, " Hello"), Word(0.5, 0.9, " there"), Word(3.0, 3.4, " again")]
    cues = cues_from_segments([Segment(0, 3.4, "", words)])
    assert [c.text for c in cues] == ["Hello there", "again"]


def test_split_long_cue_keeps_time_and_text():
    c = Cue(10, 40, "One sentence here. " * 12)
    parts = split_long_cue(c, 90)
    assert len(parts) > 1 and abs(parts[0].start - 10) < 1e-9 and abs(parts[-1].end - 40) < 1e-6
    assert " ".join(p.text for p in parts).split() == c.text.split()
