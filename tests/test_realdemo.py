import hashlib
import io
import json

import pytest

from wormscore import realdemo


def test_real_demo_project_from_cache(tmp_path):
    """No network: a fake fetch stands in for Zenodo. Checks the files, credit and config."""
    fetched = []

    def fake_fetch(name, md5, size, cache, log):
        cache.mkdir(parents=True, exist_ok=True)
        (cache / name).write_bytes(b"x")
        fetched.append(name)
        return cache / name

    project = realdemo.make_real_demo(tmp_path / "demo", log=lambda *a: None, fetch=fake_fetch,
                                      cache=tmp_path / "cache")
    assert sorted(fetched) == sorted(realdemo.FILES)
    assert all((project / "data" / n).exists() for n in realdemo.FILES)
    assert "CC BY 4.0" in (project / "data" / "ATTRIBUTION.txt").read_text(encoding="utf-8")
    cfg = json.loads((project / "config.json").read_text(encoding="utf-8"))
    rules = cfg["sources"][0]["genotypes"]
    assert all(any(n.startswith(r["match"].rstrip("*")) for r in rules) for n in realdemo.FILES)
    # the frame fits these heads (the widest is 164.2 um), so every head is drawn at the same scale
    from wormscore import config
    display = config.load(project)["display"]
    assert 164.2 < display["frame_px"] * display["display_um_per_px"] < 172


def test_the_real_demo_scores_one_identified_pair_of_neurons():
    """Every image shows the same reporter, flp-17::GFP, which marks the BAG pair, so the two cells on the
    form are the cells in every image. The two stages stand in for the two genotypes (the old demo
    compared two reporters in different neurons, and asked for "the two brightest GFP cells")."""
    assert all(n.startswith(("flp-17 L1 ", "flp-17 L2 ")) for n in realdemo.FILES)
    assert sum(n.startswith("flp-17 L1 ") for n in realdemo.FILES) == sum(n.startswith("flp-17 L2 ") for n in realdemo.FILES) == 2
    assert all(len(md5) == 32 for md5, _ in realdemo.FILES.values())
    cfg = realdemo.demo_config("data")
    assert cfg["scoring"]["neurons"] == ["BAG 1", "BAG 2"]
    assert [g["match"] for g in cfg["sources"][0]["genotypes"]] == ["flp-17 L1*", "flp-17 L2*"]
    assert any("BAG" in rule for rule in cfg["scoring"]["rules"])


def test_a_download_that_stalls_is_tried_again_then_reported_plainly(tmp_path, monkeypatch):
    """One read timeout ended the real-worm demo with a Python error (GitHub's Mac check of 1.26.14)."""
    import hashlib
    import io as _io
    body, calls = b"real worms" * 10, []

    def flaky(url, timeout, context=None):
        calls.append(url)
        if len(calls) < 3:
            raise TimeoutError("The read operation timed out")
        return _io.BytesIO(body)

    monkeypatch.setattr(realdemo.urllib.request, "urlopen", flaky)
    said = []
    path = realdemo.download("a.czi", hashlib.md5(body).hexdigest(), len(body), tmp_path, said.append)
    assert path.read_bytes() == body and len(calls) == 3 and sum("trying again" in x for x in said) == 2

    def down(url, timeout, context=None):
        raise TimeoutError("The read operation timed out")

    monkeypatch.setattr(realdemo.urllib.request, "urlopen", down)
    with pytest.raises(SystemExit, match="Could not download b.czi from Zenodo .*try the demo again"):
        realdemo.download("b.czi", "0" * 32, 5, tmp_path, said.append)
    assert not list(tmp_path.glob("*.part"))


def test_download_checks_md5_and_reuses_the_cache(tmp_path, monkeypatch):
    body = b"pretend image"
    good = hashlib.md5(body).hexdigest()
    calls = []

    def fake_urlopen(url, timeout, context=None):
        calls.append(url)
        return io.BytesIO(body)

    monkeypatch.setattr(realdemo.urllib.request, "urlopen", fake_urlopen)
    log = lambda *a: None
    with pytest.raises(RuntimeError, match="MD5"):
        realdemo.download("a b.czi", "0" * 32, len(body), tmp_path, log)
    assert not list(tmp_path.iterdir())                       # nothing half-written is kept
    path = realdemo.download("a b.czi", good, len(body), tmp_path, log)
    assert path.read_bytes() == body and "a%20b.czi" in calls[-1]
    realdemo.download("a b.czi", good, len(body), tmp_path, log)
    assert len(calls) == 2                                    # second call used the cache


def test_a_download_that_ends_early_is_tried_again(tmp_path, monkeypatch):
    """Found by review: a connection that closed early without an error was not tried again."""
    body, calls = b"real worms" * 10, []

    def short_once(url, timeout, context=None):
        calls.append(url)
        return io.BytesIO(body[:20] if len(calls) == 1 else body)

    monkeypatch.setattr(realdemo.urllib.request, "urlopen", short_once)
    path = realdemo.download("a.czi", hashlib.md5(body).hexdigest(), len(body), tmp_path, lambda *a: None)
    assert path.read_bytes() == body and len(calls) == 2
