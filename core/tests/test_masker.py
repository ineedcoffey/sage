from sage_core.m10_masking_report_client.masker import Masker, unmask


def test_same_value_same_pseudonym_and_back():
    masker = Masker([("HOST", "WIN11-T1"), ("HOST", "WIN11-T10"), ("USER", "ayse")])
    text = r"win11-t1 and WIN11-T10: C:\Users\mehmet\x.exe, ayse, 10.19.0.21, a.b@example.com"
    masked = masker.mask(text)
    assert masked == r"HOST-1 and HOST-2: C:\Users\USER-2\x.exe, USER-1, IP-1, EMAIL-1"
    back = {pseudonym: original for original, pseudonym in masker.mapping.values()}
    assert unmask(masked, back) == text.replace("win11-t1 ", "WIN11-T1 ")


def test_unmask_does_not_confuse_1_and_10():
    assert unmask("HOST-10, HOST-1, HOST-99", {"HOST-1": "a", "HOST-10": "b"}) == "b, a, HOST-99"
