from scripts.render_deploy import with_ref


def test_with_ref_preserves_existing_query():
    url = with_ref("https://api.render.com/deploy/srv-1?key=secret", "abc123")
    assert url == "https://api.render.com/deploy/srv-1?key=secret&ref=abc123"


def test_with_ref_adds_query_when_hook_has_none():
    url = with_ref("https://api.render.com/deploy/srv-1", "abc123")
    assert url == "https://api.render.com/deploy/srv-1?ref=abc123"


def test_with_ref_without_commit_is_a_noop():
    url = "https://api.render.com/deploy/srv-1?key=secret"
    assert with_ref(url, None) == url
