def test_copywriter_deps_importable():
    import anthropic  # noqa: F401
    import pydantic   # noqa: F401
    assert int(pydantic.VERSION.split(".")[0]) >= 2
