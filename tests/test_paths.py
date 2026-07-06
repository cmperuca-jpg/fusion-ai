from core.paths import ROOT, CONFIG, MEMORY


def test_paths_exist_base():
    assert ROOT.exists()
    assert CONFIG.exists()
    assert MEMORY.exists()
