import dataclasses
import typing

import litestar
import pytest
from litestar.config.app import AppConfig
from litestar.plugins import InitPluginProtocol
from litestar.plugins.opentelemetry import OpenTelemetryPlugin
from litestar.status_codes import HTTP_200_OK, HTTP_201_CREATED, HTTP_404_NOT_FOUND, HTTP_405_METHOD_NOT_ALLOWED
from litestar.testing import TestClient
from opentelemetry.instrumentation._semconv import _OpenTelemetrySemanticConventionStability
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider as SdkTracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind

from microbootstrap import LitestarSettings
from microbootstrap.bootstrappers.litestar import (
    LitestarBootstrapper,
    LitestarOpentelemetryInstrument,
    LitestarOpentelemetryInstrumentationMiddleware,
    build_litestar_route_details_from_scope,
)
from microbootstrap.config.litestar import LitestarConfig
from microbootstrap.instruments import opentelemetry_instrument
from microbootstrap.instruments.opentelemetry_instrument import OpentelemetryConfig


@pytest.fixture
def span_exporter(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    for environment_variable in ("OTEL_PYTHON_LITESTAR_EXCLUDED_URLS", "OTEL_PYTHON_EXCLUDED_URLS"):
        monkeypatch.delenv(environment_variable, raising=False)
    exporter: typing.Final = InMemorySpanExporter()

    def build_tracer_provider(*args: typing.Any, **kwargs: typing.Any) -> SdkTracerProvider:  # noqa: ANN401
        tracer_provider: typing.Final = SdkTracerProvider(*args, **kwargs)
        tracer_provider.add_span_processor(SimpleSpanProcessor(exporter))
        return tracer_provider

    monkeypatch.setattr(opentelemetry_instrument, "SdkTracerProvider", build_tracer_provider)
    return exporter


def server_span_names(span_exporter: InMemorySpanExporter) -> list[str]:
    return [span.name for span in span_exporter.get_finished_spans() if span.kind == SpanKind.SERVER]


@pytest.mark.parametrize(
    ("scope", "expected_span_name", "expected_attributes"),
    [
        (
            {
                "path": "/users/123",
                "path_template": "/users/{user_id}",
                "method": "GET",
            },
            "GET /users/{user_id}",
            {"http.route": "/users/{user_id}"},
        ),
        (
            {
                "path": "/users/123",
                "method": "POST",
            },
            "POST",
            {},
        ),
        (
            {
                "path": "/test",
            },
            "HTTP",
            {},
        ),
        (
            {
                "path_template": "",
            },
            "HTTP",
            {"http.route": ""},
        ),
        (
            {
                "path_template": " ",
            },
            "HTTP",
            {"http.route": ""},
        ),
        (
            {},
            "HTTP",
            {},
        ),
        (
            {"method": "GET"},
            "GET",
            {},
        ),
        (
            {
                "path": "/users/123",
                "path_template": "/users/{user_id}",
            },
            "HTTP /users/{user_id}",
            {"http.route": "/users/{user_id}"},
        ),
    ],
)
def test_build_litestar_route_details_from_scope(
    scope: dict[str, str],
    expected_span_name: str,
    expected_attributes: dict[str, str],
) -> None:
    span_name, attributes = build_litestar_route_details_from_scope(scope)  # type: ignore[arg-type]

    assert span_name == expected_span_name
    assert attributes == expected_attributes


def test_litestar_opentelemetry_instrument_uses_litestar_plugin(
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    minimal_opentelemetry_config.opentelemetry_exclude_urls = ["/internal.*"]
    minimal_opentelemetry_config.prometheus_metrics_path = "/metrics"
    minimal_opentelemetry_config.opentelemetry_generate_health_check_spans = False
    minimal_opentelemetry_config.health_checks_path = "/health/"
    opentelemetry_instrument: typing.Final = LitestarOpentelemetryInstrument(minimal_opentelemetry_config)
    opentelemetry_instrument.bootstrap()

    application: typing.Final = litestar.Litestar(**opentelemetry_instrument.bootstrap_before())

    plugin: typing.Final = application.plugins.get(OpenTelemetryPlugin)
    assert plugin.middleware.middleware is LitestarOpentelemetryInstrumentationMiddleware
    config: typing.Final = plugin.middleware.kwargs["config"]
    assert config.tracer_provider is opentelemetry_instrument.tracer_provider
    assert config.scope_span_details_extractor is build_litestar_route_details_from_scope
    # User regexes stay verbatim and are searched in the url, derived paths are anchored to the application path
    assert config.excluded_urls == ["/internal.*"]
    assert config.excluded_application_paths == ["^/metrics(?:/|$)", "^/health(?:/|$)"]
    assert config.exclude is None


@pytest.mark.parametrize(
    ("path", "expected_span_name", "expected_route"),
    [
        ("/users/123", "GET /users/{user_id}", "/users/{user_id}"),
        ("/users/", "GET /users", "/users"),
        ("/", "GET /", "/"),
    ],
)
def test_litestar_opentelemetry_integration_with_path_templates(
    path: str,
    expected_span_name: str,
    expected_route: str,
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    @litestar.get("/users/{user_id:int}")
    async def get_user(user_id: int) -> dict[str, int]:
        return {"user_id": user_id}

    @litestar.get("/users/")
    async def list_users() -> dict[str, str]:
        return {"message": "list of users"}

    @litestar.get("/")
    async def root() -> dict[str, str]:
        return {"message": "root"}

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[get_user, list_users, root]))
        .bootstrap()
    )

    with TestClient(app=application) as client:
        assert client.get(path).status_code == HTTP_200_OK

    server_spans: typing.Final = [span for span in span_exporter.get_finished_spans() if span.kind == SpanKind.SERVER]
    assert [span.name for span in server_spans] == [expected_span_name]
    assert server_spans[0].attributes is not None
    assert server_spans[0].attributes["http.route"] == expected_route


def test_litestar_opentelemetry_resolves_path_template_under_root_path(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    @litestar.get("/users/{user_id:int}")
    async def get_user(user_id: int) -> dict[str, int]:
        return {"user_id": user_id}

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[get_user]))
        .bootstrap()
    )

    with TestClient(app=application, root_path="/api") as client:
        assert client.get("/api/users/123").status_code == HTTP_200_OK

    assert server_span_names(span_exporter) == ["GET /users/{user_id}"]


def test_litestar_opentelemetry_http_metrics_use_path_template(
    monkeypatch: pytest.MonkeyPatch,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    # Only the stable HTTP semantic conventions put `http.route` into the duration metric
    monkeypatch.setenv("OTEL_SEMCONV_STABILITY_OPT_IN", "http")
    monkeypatch.setattr(_OpenTelemetrySemanticConventionStability, "_initialized", False)
    monkeypatch.setattr(_OpenTelemetrySemanticConventionStability, "_OTEL_SEMCONV_STABILITY_SIGNAL_MAPPING", {})

    @litestar.get("/users/{user_id:int}")
    async def get_user(user_id: int) -> dict[str, int]:
        return {"user_id": user_id}

    @litestar.post("/users/{user_id:int}")
    async def update_user(user_id: int) -> dict[str, int]:
        return {"user_id": user_id}

    # The HTTP server metrics take their attributes when the span starts, before routing, so the route
    # template has to be resolved by the extractor itself, not by renaming the span later
    metric_reader: typing.Final = InMemoryMetricReader()
    opentelemetry_instrument: typing.Final = LitestarOpentelemetryInstrument(minimal_opentelemetry_config)
    opentelemetry_instrument.bootstrap()
    opentelemetry_config: typing.Final = dataclasses.replace(
        opentelemetry_instrument.build_litestar_opentelemetry_config(),
        meter_provider=MeterProvider(metric_readers=[metric_reader]),
    )
    application: typing.Final = litestar.Litestar(
        route_handlers=[get_user, update_user], middleware=[opentelemetry_config.middleware]
    )

    with TestClient(app=application) as client:
        assert client.get("/users/1").status_code == HTTP_200_OK
        assert client.post("/users/2").status_code == HTTP_201_CREATED
        assert client.delete("/users/3").status_code == HTTP_405_METHOD_NOT_ALLOWED
        assert client.get("/missing/4").status_code == HTTP_404_NOT_FOUND

    metrics_data: typing.Final = metric_reader.get_metrics_data()
    assert metrics_data is not None
    data_points: typing.Final = [
        data_point
        for resource_metrics in metrics_data.resource_metrics
        for scope_metrics in resource_metrics.scope_metrics
        for metric in scope_metrics.metrics
        if metric.name == "http.server.request.duration"
        for data_point in metric.data.data_points
    ]
    attributes: typing.Final = [data_point.attributes or {} for data_point in data_points]
    routes: typing.Final = {
        (point_attributes.get("http.request.method"), point_attributes.get("http.route"))
        for point_attributes in attributes
    }
    assert routes == {("GET", "/users/{user_id}"), ("POST", "/users/{user_id}"), ("DELETE", None), ("GET", None)}
    raw_paths: typing.Final = {"/users/1", "/users/2", "/users/3", "/missing/4"}
    assert not any(raw_paths & {str(value) for value in point_attributes.values()} for point_attributes in attributes)


def test_litestar_opentelemetry_server_spans_use_path_template(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    @litestar.get("/users/{user_id:int}")
    async def get_user(user_id: int) -> dict[str, int]:
        return {"user_id": user_id}

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[get_user]))
        .bootstrap()
    )

    with TestClient(app=application) as client:
        assert client.get("/users/123").status_code == HTTP_200_OK

        assert client.get("/missing").status_code == HTTP_404_NOT_FOUND
        assert client.post("/users/123").status_code == HTTP_405_METHOD_NOT_ALLOWED

    server_spans: typing.Final = [span for span in span_exporter.get_finished_spans() if span.kind == SpanKind.SERVER]
    # An unmatched path keeps the method-only name without `http.route`, so a 404 scan yields one span name
    assert [span.name for span in server_spans] == ["GET /users/{user_id}", "GET", "POST"]
    assert server_spans[0].attributes is not None
    assert server_spans[0].attributes["http.route"] == "/users/{user_id}"
    assert server_spans[0].attributes["http.status_code"] == HTTP_200_OK
    assert server_spans[1].attributes is not None
    assert "http.route" not in server_spans[1].attributes
    assert server_spans[1].attributes["http.status_code"] == HTTP_404_NOT_FOUND
    assert server_spans[2].attributes is not None
    assert "http.route" not in server_spans[2].attributes


def test_litestar_opentelemetry_keeps_user_plugins(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    class UserPlugin(InitPluginProtocol):
        def on_app_init(self, app_config: AppConfig) -> AppConfig:
            return app_config

    @litestar.get("/public")
    async def public() -> None: ...

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[public], plugins=[UserPlugin()]))
        .bootstrap()
    )

    assert any(isinstance(plugin, UserPlugin) for plugin in application.plugins.init)
    assert any(isinstance(plugin, OpenTelemetryPlugin) for plugin in application.plugins.init)
    with TestClient(app=application) as client:
        client.get("/public")
    assert server_span_names(span_exporter) == ["GET /public"]


def test_litestar_opentelemetry_excludes_urls_from_settings(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    minimal_opentelemetry_config.opentelemetry_exclude_urls = ["/internal"]

    @litestar.get("/internal")
    async def internal() -> None: ...

    @litestar.get("/public")
    async def public() -> None: ...

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[internal, public]))
        .bootstrap()
    )

    with TestClient(app=application) as client:
        client.get("/internal")
        assert not span_exporter.get_finished_spans()

        client.get("/public")
    assert server_span_names(span_exporter) == ["GET /public"]


def test_litestar_opentelemetry_excludes_urls_from_environment(
    span_exporter: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    monkeypatch.setenv("OTEL_PYTHON_LITESTAR_EXCLUDED_URLS", "/from-env")
    minimal_opentelemetry_config.opentelemetry_exclude_urls = ["/from-settings"]

    @litestar.get("/from-env")
    async def from_env() -> None: ...

    @litestar.get("/from-settings")
    async def from_settings() -> None: ...

    @litestar.get("/other")
    async def other() -> None: ...

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[from_env, from_settings, other]))
        .bootstrap()
    )

    with TestClient(app=application) as client:
        client.get("/from-env")
        client.get("/from-settings")
        assert not span_exporter.get_finished_spans()

        client.get("/other")
    assert server_span_names(span_exporter) == ["GET /other"]


def test_litestar_opentelemetry_exclusions_do_not_silence_lookalike_routes(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    minimal_opentelemetry_config.opentelemetry_generate_health_check_spans = False

    @litestar.get("/api/metrics-report")
    async def metrics_report() -> None: ...

    @litestar.get("/api/health/details")
    async def health_details() -> None: ...

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[metrics_report, health_details]))
        .bootstrap()
    )

    with TestClient(app=application) as client:
        # Litestar strips the trailing slash from scope["path"], so both forms of the health path must be excluded
        for path in ("/metrics", "/health/", "/health", "/api/metrics-report", "/api/health/details"):
            assert client.get(path).status_code == HTTP_200_OK

    assert server_span_names(span_exporter) == ["GET /api/metrics-report", "GET /api/health/details"]


def test_litestar_opentelemetry_custom_metrics_path_is_excluded(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    minimal_opentelemetry_config.prometheus_metrics_path = "/custom-metrics"

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings(prometheus_metrics_path="/custom-metrics"))
        .configure_instrument(minimal_opentelemetry_config)
        .bootstrap()
    )

    with TestClient(app=application) as client:
        assert client.get("/custom-metrics").status_code == HTTP_200_OK

    assert server_span_names(span_exporter) == []


def test_litestar_opentelemetry_excludes_absolute_url_patterns(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    minimal_opentelemetry_config.opentelemetry_exclude_urls = [r"^http://testserver\.local/internal$"]

    @litestar.get("/internal")
    async def internal() -> None: ...

    @litestar.get("/internal/details")
    async def internal_details() -> None: ...

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings())
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[internal, internal_details]))
        .bootstrap()
    )

    with TestClient(app=application, base_url="http://testserver.local") as client:
        assert client.get("/internal").status_code == HTTP_200_OK
        assert client.get("/internal/details").status_code == HTTP_200_OK

    assert server_span_names(span_exporter) == ["GET /internal/details"]


def test_litestar_opentelemetry_excludes_derived_paths_under_root_path(
    span_exporter: InMemorySpanExporter,
    minimal_opentelemetry_config: OpentelemetryConfig,
) -> None:
    minimal_opentelemetry_config.prometheus_metrics_path = "/custom-metrics"
    minimal_opentelemetry_config.opentelemetry_generate_health_check_spans = False

    @litestar.get("/public")
    async def public() -> None: ...

    application: typing.Final = (
        LitestarBootstrapper(LitestarSettings(prometheus_metrics_path="/custom-metrics"))
        .configure_instrument(minimal_opentelemetry_config)
        .configure_application(LitestarConfig(route_handlers=[public]))
        .bootstrap()
    )

    with TestClient(app=application, root_path="/api") as client:
        assert client.get("/api/custom-metrics").status_code == HTTP_200_OK
        assert client.get("/api/health/").status_code == HTTP_200_OK
        assert client.get("/api/public").status_code == HTTP_200_OK

    assert server_span_names(span_exporter) == ["GET /public"]
