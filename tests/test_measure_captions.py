from kvai.measure import captions


def test_fixed_text_separated_from_captions():
    title = [(t / 2, [(100, 200, 800, 80)]) for t in range(10)]
    subs = [(t / 2, [(100, 1300, 300 + 40 * (t % 3), 70)]) for t in range(10)]
    tracks = captions._tracks([(t, a + b) for (t, a), (_, b) in zip(title, subs)])
    fixed, moving = captions.split_fixed(tracks, 3.0)
    assert len(fixed) == 1 and fixed[0].boxes[0][1] == 200 and moving


def test_change_times_only_when_caption_changes():
    A, A2, B, C = (100, 1300, 300, 70), (102, 1301, 298, 70), (100, 1300, 520, 70), (100, 1380, 300, 70)
    detected = [(0.0, [A]), (0.5, [A2]), (1.0, [B, C]), (1.5, [B, C]), (2.0, []), (2.5, [A]), (3.0, [A])]
    assert captions._change_times(detected) == [0.0, 1.0, 2.5]


def test_words_per_chunk_from_change_times():
    from kvai.models import Word
    ws = [Word(id=i, start=i * 0.3, end=i * 0.3 + 0.25, text="a", prob=1) for i in range(12)]
    assert captions._words_per_chunk([0.0, 1.2, 2.4, 3.6], ws) == [4, 4, 4]


def test_dominant_colors_white_and_yellow():
    import numpy as np
    img = np.full((200, 600, 3), 90, np.uint8)
    img[50:150, 20:300] = (255, 255, 255)
    img[50:150, 320:580] = (0, 220, 255)
    main, hi = captions.dominant_colors(img, [(0, 0, 600, 200)])
    assert main == "#FFFFFF" and hi is not None


def test_line_count_merges_boxes_on_same_row():
    same_row = [(100, 1300, 200, 70), (320, 1302, 260, 68)]      # một dòng bị tách 2 hộp (từ đổi màu)
    two_rows = [(100, 1300, 500, 70), (120, 1385, 460, 70)]
    assert captions._line_count(same_row) == 1 and captions._line_count(two_rows) == 2
