# The 10 cases against 6 transcript formats

| Transcript file | Format | Cases passed | FI judge agrees |
|---|---|---|---|
| data/transcript_port_ellery.jsonl | jsonl | 10/10 | 8/10 |
| data/samples/interview_labeled.srt | srt | 10/10 | 8/10 |
| data/samples/interview_zoom.vtt | vtt | 10/10 | 8/10 |
| data/samples/interview_voice_tags.vtt | vtt | 10/10 | 8/10 |
| data/samples/interview_brackets.txt | txt | 10/10 | 8/10 |
| data/samples/interview_otter.txt | txt | 10/10 | 8/10 |

Plus data/samples/interview_youtube_no_speakers.srt (no speaker labels): 0 approved, 6 sent to an editor, 4 blocked (tests/test_importers.py).
