from site_check_api.settings import (
    ALLOWED_ORIGINS_ENV,
    DEFAULT_ALLOWED_ORIGINS,
    DEFAULT_QGIS_SERVER_URL,
    QGIS_SERVER_URL_ENV,
    settings_from_env,
)


def test_defaults_point_at_the_local_compose_server() -> None:
    settings = settings_from_env({})

    assert settings.qgis_server_url == DEFAULT_QGIS_SERVER_URL
    assert settings.allowed_origins == DEFAULT_ALLOWED_ORIGINS


def test_environment_overrides_the_defaults() -> None:
    settings = settings_from_env(
        {
            QGIS_SERVER_URL_ENV: "http://qgis-server/ows/",
            ALLOWED_ORIGINS_ENV: " https://a.example , https://b.example ,",
        }
    )

    assert settings.qgis_server_url == "http://qgis-server/ows/"
    assert settings.allowed_origins == ("https://a.example", "https://b.example")
