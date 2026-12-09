from kvai import cache


def test_cache_fresh_after_mark(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x", encoding="utf-8")
    fp = cache.fingerprint([f], {"k": 1})
    assert not cache.is_fresh(tmp_path, "prep", fp)
    cache.mark(tmp_path, "prep", fp)
    assert cache.is_fresh(tmp_path, "prep", fp) and not cache.is_fresh(tmp_path, "prep", cache.fingerprint([f], {"k": 2}))
