from sshot.process_watch import normalize_process_names


def test_normalize_process_names():
    assert normalize_process_names(["WeChat.exe", " weixin ", "", "WeChat.exe"]) == [
        "WeChat.exe",
        "weixin.exe",
    ]


def test_normalize_accepts_case_insensitive_duplicates():
    assert normalize_process_names(["WeChat", "wechat.exe", "WEIXIN.EXE"]) == [
        "WeChat.exe",
        "WEIXIN.EXE",
    ]
