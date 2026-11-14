import app


def test_app_package_imports_and_has_docstring():
    assert app.__doc__ and app.__doc__.strip()
