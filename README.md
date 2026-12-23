<p align="center">
    <img src="https://raw.githubusercontent.com/community-of-python/microbootstrap/main/logo.svg" width="350">
</p>
<br>
<p align="center">
    <a href="https://codecov.io/gh/community-of-python/microbootstrap" target="_blank"><img src="https://codecov.io/gh/community-of-python/microbootstrap/branch/main/graph/badge.svg"></a>
    <a href="https://pypi.org/project/microbootstrap/" target="_blank"><img src="https://img.shields.io/pypi/pyversions/microbootstrap"></a>
    <a href="https://pypi.org/project/microbootstrap/" target="_blank"><img src="https://img.shields.io/pypi/v/microbootstrap"></a>
    <a href="https://pypistats.org/packages/microbootstrap" target="_blank"><img src="https://img.shields.io/pypi/dm/microbootstrap"></a>
</p>

<b>microbootstrap</b> assists you in creating applications with all the necessary instruments already set up.

```python
# settings.py
from microbootstrap import LitestarSettings


class YourSettings(LitestarSettings):
    ...  # Your settings are stored here


settings = YourSettings()


# application.py
import litestar
from microbootstrap.bootstrappers.litestar import LitestarBootstrapper

from your_application.settings import settings

# Use the Litestar application!
application: litestar.Litestar = LitestarBootstrapper(settings).bootstrap()
```

With <b>microbootstrap</b>, you receive an application with lightweight built-in support for:

- `sentry`
- `prometheus`
- `opentelemetry`
- `logging`
- `cors`
- `swagger` - offline UI assets, OpenAPI security definitions, and optional Accept-version documentation
- `health-checks`

Those instruments can be bootstrapped for:

- `fastapi`,
- `litestar`,
- or `faststream` service,
- or `fastmcp` service,
- or even a service that doesn't use one of these frameworks.

Interested? Let's dive right in ⚡

## Table of Contents

- [Installation](#installation)
- [Quickstart](#quickstart)
- [Settings](#settings)
- [Service settings](#service-settings)
- [Instruments](#instruments)
  - [Sentry](#sentry)
  - [Prometheus](#prometheus)
  - [Opentelemetry](#opentelemetry)
  - [Logging](#logging)
  - [CORS](#cors)
  - [Swagger](#swagger)
  - [Health checks](#health-checks)
- [Configuration](#configuration)
  - [Instruments configuration](#instruments-configuration)
  - [Application configuration](#application-configuration)
- [Advanced](#advanced)

## Installation

Also, you can specify extras during installation for concrete framework:

- `fastapi`
- `litestar`
- `faststream` (ASGI app)
- `fastmcp`

Also we have `granian` extra that is requires for `create_granian_server`.

For uv:

```bash
uv add "microbootstrap[fastapi]"
```

For poetry:

```bash
poetry add microbootstrap -E fastapi
```

For pip:

```bash
pip install "microbootstrap[fastapi]"
```

## Quickstart

To configure your application, you can use the settings object.

```python
from microbootstrap import LitestarSettings


class YourSettings(LitestarSettings):
    # General settings
    service_debug: bool = False
    service_name: str = "my-awesome-service"

    # Sentry settings
    sentry_dsn: str = "your-sentry-dsn"

    # Prometheus settings
    prometheus_metrics_path: str = "/my-path"

    # Opentelemetry settings
    opentelemetry_container_name: str = "your-container"
    opentelemetry_endpoint: str = "/opentelemetry-endpoint"



settings = YourSettings()
```

Next, use the `Bootstrapper` object to create an application based on your settings.

```python
import litestar
from microbootstrap.bootstrappers.litestar import LitestarBootstrapper

application: litestar.Litestar = LitestarBootstrapper(settings).bootstrap()
```

This approach will provide you with an application that has all the essential instruments already set up for you.

### FastAPI

```python
import fastapi

from microbootstrap import FastApiSettings
from microbootstrap.bootstrappers.fastapi import FastApiBootstrapper


class YourSettings(FastApiSettings):
    # General settings
    service_debug: bool = False
    service_name: str = "my-awesome-service"

    # Sentry settings
    sentry_dsn: str = "your-sentry-dsn"

    # Prometheus settings
    prometheus_metrics_path: str = "/my-path"

    # Opentelemetry settings
    opentelemetry_container_name: str = "your-container"
    opentelemetry_endpoint: str = "/opentelemetry-endpoint"


settings = YourSettings()

application: fastapi.FastAPI = FastApiBootstrapper(settings).bootstrap()
```

### FastStream

```python
from faststream.asgi import AsgiFastStream

from microbootstrap import FastStreamSettings
from microbootstrap.bootstrappers.faststream import FastStreamBootstrapper


class YourSettings(FastStreamSettings):
    # General settings
    service_debug: bool = False
    service_name: str = "my-awesome-service"

    # Sentry settings
    sentry_dsn: str = "your-sentry-dsn"

    # Prometheus settings
    prometheus_metrics_path: str = "/my-path"

    # Opentelemetry settings
    opentelemetry_container_name: str = "your-container"
    opentelemetry_endpoint: str = "/opentelemetry-endpoint"


settings = YourSettings()

application: AsgiFastStream = FastStreamBootstrapper(settings).bootstrap()
```

### FastMCP

```python
from fastmcp import FastMCP

from microbootstrap import FastMcpSettings
from microbootstrap.bootstrappers.fastmcp import FastMcpBootstrapper


class YourSettings(FastMcpSettings):
    service_debug: bool = False
    service_name: str = "my-awesome-mcp-service"
    service_description: str = "MCP server for internal tools"

    sentry_dsn: str = "your-sentry-dsn"


settings = YourSettings()

application: FastMCP = FastMcpBootstrapper(settings).bootstrap()
```

## Settings

The settings object is the core of microbootstrap.

All framework-related settings inherit from the `BaseServiceSettings` object. `BaseServiceSettings` defines parameters for the service and various instruments.

However, the number of parameters is <b>not confined</b> to those defined in `BaseServiceSettings`. You can add as many as you need.

These parameters can be sourced from your environment. By default, no prefix is added to these parameters.

Example:

```python
class YourSettings(BaseServiceSettings):
    service_debug: bool = True
    service_name: str = "micro-service"

    your_awesome_parameter: str = "really awesome"

    ... # Other settings here
```

To source `your_awesome_parameter` from the environment, set the environment variable named `YOUR_AWESOME_PARAMETER`.

If you prefer to use a prefix when sourcing parameters, set the `ENVIRONMENT_PREFIX` environment variable in advance.

Example:

```bash
$ export ENVIRONMENT_PREFIX=YOUR_PREFIX_
```

Then the settings object will attempt to source the variable named `YOUR_PREFIX_YOUR_AWESOME_PARAMETER`.

## Service settings

Each settings object for every framework includes service parameters that can be utilized by various instruments.

You can configure them manually, or set the corresponding environment variables and let <b>microbootstrap</b> to source them automatically.

```python
from microbootstrap.settings import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    service_debug: bool = True
    service_environment: str | None = None
    service_name: str = "micro-service"
    service_description: str = "Micro service description"
    service_version: str = "1.0.0"

    ... # Other settings here

```

## Instruments

At present, the following instruments are supported for bootstrapping:

- `sentry`
- `prometheus`
- `opentelemetry`
- `pyroscope`
- `logging`
- `cors`
- `swagger`

Let's clarify the process required to bootstrap these instruments.

### [Sentry](https://sentry.io/)

To bootstrap Sentry, you must provide at least the `sentry_dsn`.
Additional parameters can also be supplied through the settings object.

```python
from microbootstrap.settings import BaseServiceSettings


class YourSettings(BaseServiceSettings):
    service_environment: str | None = None

    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float | None = None
    sentry_sample_rate: float = pydantic.Field(default=1.0, le=1.0, ge=0.0)
    sentry_max_breadcrumbs: int = 15
    sentry_max_value_length: int = 16384
    sentry_attach_stacktrace: bool = True
    sentry_integrations: list[Integration] = []
    sentry_additional_params: dict[str, typing.Any] = {}
    sentry_tags: dict[str, str] | None = None
    sentry_opentelemetry_trace_url_template: str | None = None
    sentry_opentelemetry_baggage_keys: set[str] = set()
    sentry_opentelemetry_baggage_url_templates: dict[str, str] = {}

    ... # Other settings here
```

These settings are subsequently passed to the [sentry-sdk](https://pypi.org/project/sentry-sdk/) package, finalizing your Sentry integration.

Parameter descriptions:

- `service_environment` - The environment name for Sentry events.
- `sentry_dsn` - The Data Source Name for your Sentry project.
- `sentry_traces_sample_rate` - The rate at which traces are sampled (via Sentry Tracing, not OpenTelemetry).
- `sentry_sample_rate` - The rate at which transactions are sampled.
- `sentry_max_breadcrumbs` - The maximum number of breadcrumbs to keep.
- `sentry_max_value_length` - The maximum length of values in Sentry events.
- `sentry_attach_stacktrace` - Whether to attach stacktraces to messages.
- `sentry_integrations` - A list of Sentry integrations to enable.
- `sentry_additional_params` - Additional parameters to pass to Sentry SDK.
- `sentry_tags` - Tags to apply to all Sentry events.
- `sentry_opentelemetry_trace_url_template` - Template for OpenTelemetry trace URLs to add to Sentry events (example: `"https://example.com/traces/{trace_id}"`).
- `sentry_opentelemetry_baggage_keys` - Baggage keys to copy into searchable Sentry tags.
- `sentry_opentelemetry_baggage_url_templates` - Maps baggage keys to URL templates added to Sentry event extra data as `<key>_url`. The placeholder must match the baggage key and its value is URL-encoded (example: `{"conversation_id": "https://example.com/logs/{conversation_id}"}`).

### [Prometheus](https://prometheus.io/)

Prometheus integration presents a challenge because the underlying libraries for `FastAPI`, `Litestar` and `FastStream` differ significantly, making it impossible to unify them under a single interface. As a result, the Prometheus settings for `FastAPI`, `Litestar`, `FastStream` and `FastMCP` must be configured separately.

#### FastAPI

To bootstrap prometheus you have to provide `prometheus_metrics_path`

```python
from microbootstrap.settings import FastApiSettings


class YourSettings(FastApiSettings):
    service_name: str

    prometheus_metrics_path: str = "/metrics"
    prometheus_metrics_include_in_schema: bool = False
    prometheus_instrumentator_params: dict[str, typing.Any] = {}
    prometheus_instrument_params: dict[str, typing.Any] = {}
    prometheus_expose_params: dict[str, typing.Any] = {}

    ... # Other settings here
```

Parameters description:

- `service_name` - will be attached to metrics's names, but has to be named in [snake_case](https://en.wikipedia.org/wiki/Snake_case).
- `prometheus_metrics_path` - path to metrics handler.
- `prometheus_metrics_include_in_schema` - whether to include metrics route in OpenAPI schema.
- `prometheus_instrumentator_params` - will be passed to `Instrumentor` during initialization.
- `prometheus_instrument_params` - will be passed to `Instrumentor.instrument(...)`.
- `prometheus_expose_params` - will be passed to `Instrumentor.expose(...)`.

FastAPI prometheus bootstrapper uses [prometheus-fastapi-instrumentator](https://github.com/trallnag/prometheus-fastapi-instrumentator) that's why there are three different dict for parameters.

#### Litestar

To bootstrap prometheus you have to provide `prometheus_metrics_path`

```python
from microbootstrap.settings import LitestarSettings


class YourSettings(LitestarSettings):
    service_name: str

    prometheus_metrics_path: str = "/metrics"
    prometheus_additional_params: dict[str, typing.Any] = {}

    ... # Other settings here
```

Parameters description:

- `service_name` - will be attached to metric's names, there are no name restrictions.
- `prometheus_metrics_path` - path to metrics handler.
- `prometheus_additional_params` - will be passed to `litestar.contrib.prometheus.PrometheusConfig`.

#### FastStream

To bootstrap prometheus you have to provide `prometheus_metrics_path` and `prometheus_middleware_cls`:

```python
from microbootstrap import FastStreamSettings
from faststream.redis.prometheus import RedisPrometheusMiddleware


class YourSettings(FastStreamSettings):
    service_name: str

    prometheus_metrics_path: str = "/metrics"
    prometheus_middleware_cls: type[FastStreamPrometheusMiddlewareProtocol] | None = RedisPrometheusMiddleware

    ... # Other settings here
```

Parameters description:

- `service_name` - will be attached to metric's names, there are no name restrictions.
- `prometheus_metrics_path` - path to metrics handler.
- `prometheus_middleware_cls` - Prometheus middleware for your broker.

#### FastMCP

`FastMcpSettings` include the Prometheus settings, so the metrics route is registered by default:

```python
from microbootstrap import FastMcpSettings


class YourSettings(FastMcpSettings):
    service_name: str

    prometheus_metrics_path: str = "/metrics"
    prometheus_register_route: bool = True
    prometheus_registry: CollectorRegistry | None = None
    prometheus_instrumentator_params: dict[str, typing.Any] = {}
    prometheus_instrument_params: dict[str, typing.Any] = {}
    prometheus_custom_labels: dict[str, typing.Any] = {}
    prometheus_tool_metrics: bool = True

    ... # Other settings here
```

Every ASGI application returned by `http_app()` is instrumented with
[prometheus-fastapi-instrumentator](https://github.com/trallnag/prometheus-fastapi-instrumentator), the same library the FastAPI bootstrapper uses,
so requests are counted in `http_requests_total`, `http_request_duration_seconds` and friends by route template
(`handler="/mcp"`, `handler="/health/"`); requests to unknown paths are grouped into `handler="none"` and the metrics route itself is not counted.

Parameters description:

- `prometheus_metrics_path` - path to metrics handler.
- `prometheus_register_route` - set to `False` to serve the registry yourself.
- `prometheus_registry` - registry to expose and to register the request metrics in, the global one by default.
- `prometheus_instrumentator_params` - will be passed to `Instrumentator` during initialization (`excluded_handlers` and `registry` are set by default and can be overridden here).
- `prometheus_instrument_params` - will be passed to `Instrumentator.instrument(...)`.
- `prometheus_custom_labels` - will be added to every request and tool call metric.
- `prometheus_tool_metrics` - count tool calls in `fastmcp_tool_calls_total{tool, status}` (`status` is `success` or `error`) and `fastmcp_tool_call_duration_seconds{tool}` through a FastMCP middleware; set to `False` to turn it off.

### [OpenTelemetry](https://opentelemetry.io/)

To bootstrap OpenTelemetry, you must provide `opentelemetry_endpoint` or set `opentelemetry_log_traces` to `True`.

However, additional parameters can also be supplied if needed.

```python
from microbootstrap.settings import BaseServiceSettings, FastStreamPrometheusMiddlewareProtocol
from microbootstrap.instruments.opentelemetry_instrument import OpenTelemetryInstrumentor


class YourSettings(BaseServiceSettings):
    service_name: str
    service_version: str

    opentelemetry_service_name: str | None = None
    opentelemetry_container_name: str | None = None
    opentelemetry_endpoint: str | None = None
    opentelemetry_namespace: str | None = None
    opentelemetry_insecure: bool = True
    opentelemetry_instrumentors: list[OpenTelemetryInstrumentor] = []
    opentelemetry_exclude_urls: list[str] = ["/metrics"]
    opentelemetry_baggage_span_attributes: dict[str, str] = {}

    ... # Other settings here
```

Parameters description:

- `service_name` - will be passed to the `Resource`.
- `service_version` - will be passed to the `Resource`.
- `opentelemetry_service_name` - if provided, will be passed to the `Resource` instead of `service_name`.
- `opentelemetry_endpoint` - will be passed to `OTLPSpanExporter` as endpoint.
- `opentelemetry_namespace` - will be passed to the `Resource`.
- `opentelemetry_insecure` - is opentelemetry connection secure.
- `opentelemetry_container_name` - will be passed to the `Resource`.
- `opentelemetry_instrumentors` - a list of extra instrumentors.
- `opentelemetry_exclude_urls` - extra url regexes that produce no server spans (empty by default). `prometheus_metrics_path` is always excluded; for FastAPI and FastMCP it is matched as a whole path, so `/metrics` excludes neither `/api/metrics` nor `/metrics-report`. For Litestar they are combined with `OTEL_PYTHON_LITESTAR_EXCLUDED_URLS` (or `OTEL_PYTHON_EXCLUDED_URLS`), for FastMCP with `OTEL_PYTHON_STARLETTE_EXCLUDED_URLS` (or `OTEL_PYTHON_EXCLUDED_URLS`).
- `opentelemetry_log_traces` - traces will be logged to stdout.
- `opentelemetry_generate_health_check_spans` - generate spans for health check handlers if `True`; if `False`, `health_checks_path` is added to the excluded urls.
- `opentelemetry_baggage_span_attributes` - maps allowed baggage keys to attributes added to local server and consumer spans.

These settings are subsequently passed to [opentelemetry](https://opentelemetry.io/), finalizing your Opentelemetry integration.

If an authoritative baggage value becomes available only after the current span has started, pass the same mapping to
`opentelemetry_baggage_scope` to also materialize that value on the already-started span:

```python
from microbootstrap import opentelemetry_baggage_scope


with opentelemetry_baggage_scope(
    {"conversation_id": conversation_id},
    current_span_attributes=settings.opentelemetry_baggage_span_attributes,
):
    ...
```

Only non-`None` baggage values supplied to the scope and present in the mapping are added to a recording current span.

#### FastStream

For FastStream you also should pass `opentelemetry_middleware_cls` - OpenTelemetry middleware for your broker

```python
from microbootstrap import FastStreamSettings, FastStreamTelemetryMiddlewareProtocol
from faststream.redis.opentelemetry import RedisTelemetryMiddleware


class YourSettings(FastStreamSettings):
    ...
    opentelemetry_middleware_cls: type[FastStreamTelemetryMiddlewareProtocol] | None = RedisTelemetryMiddleware
    ...
```

#### FastMCP

`FastMcpSettings` include all OpenTelemetry settings, so tracing is enabled with `opentelemetry_endpoint` alone:

```python
from fastmcp import FastMCP
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

from microbootstrap import FastMcpSettings
from microbootstrap.bootstrappers.fastmcp import FastMcpBootstrapper
from microbootstrap.instruments.opentelemetry_instrument import OpenTelemetryInstrumentor


class YourSettings(FastMcpSettings):
    opentelemetry_endpoint: str | None = "otel-collector:4317"
    opentelemetry_instrumentors: list[OpenTelemetryInstrumentor] = [OpenTelemetryInstrumentor(HTTPXClientInstrumentor())]


application: FastMCP = FastMcpBootstrapper(YourSettings()).bootstrap()
http_application = application.http_app(path="/mcp")
```

FastMCP creates its ASGI application only when `http_app()` is called (directly or by `application.run(transport="http")`),
so `SERVER` spans are added to every application returned by `http_app()`. Each request to it is wrapped in
[`OpenTelemetryMiddleware`](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/asgi/asgi.html)
and produces a span named like `POST /mcp` or `GET /health/` with the `http.route` attribute and the response status code.
Requests to unknown paths produce spans named after the HTTP method only, without `http.route`.

- `opentelemetry_endpoint` - OTLP endpoint for exported traces.
- `opentelemetry_instrumentors` - extra instrumentors, e.g. for HTTP clients used by your tools.
- `opentelemetry_exclude_urls` - extra url regexes without spans, empty by default; `prometheus_metrics_path` is always excluded. Combined with `OTEL_PYTHON_STARLETTE_EXCLUDED_URLS`.
- `opentelemetry_generate_health_check_spans` - set to `False` to skip spans for `health_checks_path`.
- The status code attribute name depends on `OTEL_SEMCONV_STABILITY_OPT_IN`: `http.status_code` when unset,
  `http.response.status_code` for `http`, both for `http/dup`.

Applications already instrumented by `StarletteInstrumentor` are left as is, so the request is never traced twice.
To post-process every created ASGI application yourself, use `add_http_application_postprocessor` on the bootstrapped application:

```python
application = FastMcpBootstrapper(settings).bootstrap()
application.add_http_application_postprocessor(lambda http_application: http_application)
```

### [Pyroscope](https://pyroscope.io)

To integrate Pyroscope, specify the `pyroscope_endpoint`.

- The `opentelemetry_service_name` will be used as the application name.
- `service_namespace` tag will be added with `opentelemetry_namespace` value.
- You can also set `pyroscope_sample_rate`, `pyroscope_auth_token`, `pyroscope_tags` and `pyroscope_additional_params` — params that will be passed to `pyroscope.configure`.

When both Pyroscope and OpenTelemetry are enabled, profile span IDs will be included in traces using [`pyroscope-otel`](https://github.com/grafana/otel-profiling-python) for correlation.

Note that Pyroscope integration is not supported on Windows and Python 3.15 yet.

### Logging

<b>microbootstrap</b> provides in-memory JSON logging through the use of [structlog](https://pypi.org/project/structlog/).
For more information on in-memory logging, refer to [MemoryHandler](https://docs.python.org/3/library/logging.handlers.html#memoryhandler).

To utilize this feature, your application must be in non-debug mode, meaning `service_debug` should be set to `False`.

In debug mode, Rich tracebacks include the exception and stack frames but omit local variables by default.
Set `logging_debug_traceback_show_locals=True` to include them in both structlog and standard-library logs during debugging.

```python
import logging

from microbootstrap.settings import BaseServiceSettings


class YourSettings(BaseServiceSettings):
    service_debug: bool = False

    logging_log_level: int = logging.INFO
    logging_flush_level: int = logging.ERROR
    logging_buffer_capacity: int = 10
    logging_unset_handlers: list[str] = ["uvicorn", "uvicorn.access"]
    logging_extra_processors: list[typing.Any] = []
    logging_exclude_endpoints: list[str] = ["/health/", "/metrics"]
    logging_turn_off_middleware: bool = False
```

Parameters description:

- `logging_log_level` - The default log level.
- `logging_flush_level` - All messages will be flushed from the buffer when a log with this level appears.
- `logging_buffer_capacity` - The number of messages your buffer will store before being flushed.
- `logging_unset_handlers` - Unset logger handlers.
- `logging_extra_processors` - Set additional structlog processors if needed.
- `logging_exclude_endpoints` - Exclude logging on specific endpoints.
- `logging_turn_off_middleware` - Turning off logging middleware.

### CORS

```python
from microbootstrap.settings import BaseServiceSettings


class YourSettings(BaseServiceSettings):
    cors_allowed_origins: list[str] = pydantic.Field(default_factory=list)
    cors_allowed_methods: list[str] = pydantic.Field(default_factory=list)
    cors_allowed_headers: list[str] = pydantic.Field(default_factory=list)
    cors_exposed_headers: list[str] = pydantic.Field(default_factory=list)
    cors_allowed_credentials: bool = False
    cors_allowed_origin_regex: str | None = None
    cors_max_age: int = 600
```

Parameter descriptions:

- `cors_allowed_origins` - A list of origins that are permitted.
- `cors_allowed_methods` - A list of HTTP methods that are allowed.
- `cors_allowed_headers` - A list of headers that are permitted.
- `cors_exposed_headers` - A list of headers that are exposed via the 'Access-Control-Expose-Headers' header.
- `cors_allowed_credentials` - A boolean value that dictates whether or not to set the 'Access-Control-Allow-Credentials' header.
- `cors_allowed_origin_regex` - A regex used to match against origins.
- `cors_max_age` - The response caching Time-To-Live (TTL) in seconds, defaults to 600.

### Swagger

```python
from microbootstrap.settings import BaseServiceSettings


class YourSettings(BaseServiceSettings):
    service_name: str = "micro-service"
    service_description: str = "Micro service description"
    service_version: str = "1.0.0"
    service_static_path: str = "/static"

    swagger_path: str = "/docs"
    swagger_offline_docs: bool = False
    swagger_extra_params: dict[str, Any] = {}
```

Parameter descriptions:

- `service_name` - The name of the service, which will be displayed in the documentation.
- `service_description` - A brief description of the service, which will also be displayed in the documentation.
- `service_version` - The current version of the service.
- `service_static_path` - The path for static files in the service.
- `swagger_path` - The path where the documentation can be found.
- `swagger_offline_docs` - A boolean value that, when set to True, allows the Swagger JS bundles to be accessed offline. This is because the service starts to host via static.
- `swagger_extra_params` - Additional parameters to pass into the OpenAPI configuration.

#### OpenAPI security schemes

Security schemes are disabled by default. They add reusable OpenAPI definitions under
`components.securitySchemes`; they do not authenticate requests or add global or operation-level security requirements.
Keep requirements and authentication in your application routes and dependencies.

```python
from microbootstrap import (
    LitestarSettings,
    OpenApiHttpSecurityScheme,
)


class Settings(LitestarSettings):
    security_schemes: dict[str, OpenApiHttpSecurityScheme] = {
        "serviceAuth": OpenApiHttpSecurityScheme(scheme="bearer", bearer_format="JWT"),
    }
```

HTTP, API key, OAuth 2.0, and OpenID Connect definitions are supported by `SwaggerConfig`. Annotating a consumer
setting with a concrete scheme class intentionally rejects other kinds for that consumer. Python field names and
OpenAPI aliases are accepted; output uses canonical names such as `bearerFormat`, `in`, `tokenUrl`, and
`openIdConnectUrl`. A same-named definition must be identical to the service-owned definition or schema generation
raises `ValueError`.

The definitions are added to the framework's normal schema. Repeated schema reads remain stable; after correcting
a configuration conflict, rebuild the application.

#### API-version documentation

Version documentation is disabled by default. It describes supported versions in OpenAPI without implementing
runtime version negotiation.

```python
from microbootstrap import LitestarSettings, OpenApiOperationVersionOverride, OpenApiVersionDocsConfig


class Settings(LitestarSettings):
    openapi_version_docs: OpenApiVersionDocsConfig | None = OpenApiVersionDocsConfig(
        vendor_media_type="application/vnd.example+json",
        supported_versions=("1.0",),
        operation_versions=(
            OpenApiOperationVersionOverride(path="/widgets", method="post", supported_versions=("2.0",)),
            OpenApiOperationVersionOverride(path="/internal/widgets", method="get", supported_versions=()),
        ),
    )
```

Set `openapi_version_docs` to `None` to disable version documentation. A configured non-empty global
`supported_versions` list adds an `x-accept-versioning` extension and matching description text to each operation.
`operation_versions` replaces that list for one exact path and lower-case HTTP method; an explicit empty tuple skips
microbootstrap's additions for that operation without asserting that no service-owned version metadata exists. This does
not negotiate requests, add an `Accept` parameter, change response media types, or provide a Swagger UI version selector.

Repeated schema reads remain stable. A conflicting service-owned `x-accept-versioning` extension raises `ValueError`;
correct the configuration and rebuild the application. Litestar supports its standard `Operation` type for version
documentation and rejects other custom operation subclasses.

#### FastStream AsyncAPI documentation

AsyncAPI documentation is available by default under `/asyncapi` route. You can change that by setting `asyncapi_path`:

```python
from microbootstrap import FastStreamSettings


class YourSettings(FastStreamSettings):
    asyncapi_path: str | None = None
```

### Health checks

```python
from microbootstrap.settings import BaseServiceSettings


class YourSettings(BaseServiceSettings):
    service_name: str = "micro-service"
    service_version: str = "1.0.0"

    health_checks_enabled: bool = True
    health_checks_path: str = "/health/"
    health_checks_include_in_schema: bool = False
```

Parameter descriptions:

- `service_name` - Will be displayed in health check response.
- `service_version` - Will be displayed in health check response.
- `health_checks_enabled` - Must be True to enable health checks.
- `health_checks_path` - Path for health check handler.
- `health_checks_include_in_schema` - Must be True to include `health_checks_path` (`/health/`) in OpenAPI schema.

### API metadata

Set `api_metadata_enabled=True` in `FastApiSettings` or `LitestarSettings` to enable
both generated OpenAPI descriptions and HTTP error titles. It defaults to `False`
and can also be enabled with `API_METADATA_ENABLED=true` (with the configured
`ENVIRONMENT_PREFIX`, if any). No separate instrument configuration is required.

For Litestar, this also preserves Pydantic model docstrings and `Field(description=...)`
metadata on `TypedDict` properties during schema generation, including nested and
referenced models. Explicit descriptions and application-provided schema plugins
take precedence. Validation, serialization and field constraints remain unchanged.
Pydantic `RootModel` schemas describe the root value rather than a `root` property,
including roots nested inside other models and recursive root collections.

```python
from microbootstrap import FastApiSettings
from microbootstrap.bootstrappers.fastapi import FastApiBootstrapper

app = FastApiBootstrapper(FastApiSettings(api_metadata_enabled=True)).bootstrap()
```

Default HTTP errors receive the HTTP status phrase as `title`, alongside the
framework's existing fields, status and headers. Generated validation schemas
and examples reflect that response. Application, router and route exception
handlers retain ownership of the payloads and schemas of the status codes they
handle: a status 500 handler keeps handling unexpected exceptions and does not
block titles on client error schemas. Debug tracebacks retain
the framework's native behavior. Error titles also work with Swagger disabled.
This setting does not document authentication, change successful responses or
certify compliance with an API standard.

`api_metadata_enabled` replaces the description-only `openapi_descriptions_enabled`
option from 1.8.0. Migrate existing settings and environment variables to the new
name; enabling it also changes default HTTP error bodies as described above.

## Configuration

While settings provide a convenient mechanism, it's not always feasible to store everything within them.

There may be cases where you need to configure a tool directly. Here's how it can be done.

### Instruments configuration

To manually configure an instrument, you need to import one of the available configurations from <b>microbootstrap</b>:

- `SentryConfig`
- `OpentelemetryConfig`
- `PrometheusConfig`
- `LoggingConfig`
- `SwaggerConfig`
- `CorsConfig`

These configurations can then be passed into the `.configure_instrument` or `.configure_instruments` bootstrapper methods.

```python
import litestar

from microbootstrap.bootstrappers.litestar import LitestarBootstrapper
from microbootstrap import SentryConfig, OpentelemetryConfig


application: litestar.Litestar = (
    LitestarBootstrapper(settings)
    .configure_instrument(SentryConfig(sentry_dsn="https://new-dsn"))
    .configure_instrument(OpentelemetryConfig(opentelemetry_endpoint="/new-endpoint"))
    .bootstrap()
)
```

Alternatively,

```python
import litestar

from microbootstrap.bootstrappers.litestar import LitestarBootstrapper
from microbootstrap import SentryConfig, OpentelemetryConfig


application: litestar.Litestar = (
    LitestarBootstrapper(settings)
    .configure_instruments(
        SentryConfig(sentry_dsn="https://examplePublicKey@o0.ingest.sentry.io/0"),
        OpentelemetryConfig(opentelemetry_endpoint="/new-endpoint")
    )
    .bootstrap()
)
```

### Application configuration

The application can be configured in a similar manner:

```python
import litestar

from microbootstrap.config.litestar import LitestarConfig
from microbootstrap.bootstrappers.litestar import LitestarBootstrapper
from microbootstrap import SentryConfig, OpentelemetryConfig


@litestar.get("/my-handler")
async def my_handler() -> str:
    return "Ok"

application: litestar.Litestar = (
    LitestarBootstrapper(settings)
    .configure_application(LitestarConfig(route_handlers=[my_handler]))
    .bootstrap()
)
```

> ### Important
>
> When configuring parameters with simple data types such as: `str`, `int`, `float`, etc., these variables overwrite previous values.
>
> Example:
>
> ```python
> from microbootstrap import LitestarSettings, SentryConfig
>
>
> class YourSettings(LitestarSettings):
>     sentry_dsn: str = "https://my-sentry-dsn"
>
>
> application: litestar.Litestar = (
>     LitestarBootstrapper(YourSettings())
>     .configure_instrument(
>         SentryConfig(sentry_dsn="https://my-new-configured-sentry-dsn")
>     )
>     .bootstrap()
> )
> ```
>
> In this example, the application will be bootstrapped with the new `https://my-new-configured-sentry-dsn` Sentry DSN, replacing the old one.
>
> However, when you configure parameters with complex data types such as: `list`, `tuple`, `dict`, or `set`, they are expanded or merged.
>
> Example:
>
> ```python
> from microbootstrap import LitestarSettings, PrometheusConfig
>
>
> class YourSettings(LitestarSettings):
>     prometheus_additional_params: dict[str, Any] = {"first_value": 1}
>
>
> application: litestar.Litestar = (
>     LitestarBootstrapper(YourSettings())
>     .configure_instrument(
>         PrometheusConfig(prometheus_additional_params={"second_value": 2})
>     )
>     .bootstrap()
> )
> ```
>
> In this case, Prometheus will receive `{"first_value": 1, "second_value": 2}` inside `prometheus_additional_params`. This is also true for `list`, `tuple`, and `set`.

### Using microbootstrap without a framework

When working on projects that don't use Litestar or FastAPI, you can still take advantage of monitoring and logging capabilities using `InstrumentsSetupper`. This class sets up Sentry, OpenTelemetry, Pyroscope and Logging instruments in a way that's easy to integrate with your project.

You can use `InstrumentsSetupper` as a context manager, like this:

```python
from microbootstrap.instruments_setupper import InstrumentsSetupper
from microbootstrap import InstrumentsSetupperSettings


class YourSettings(InstrumentsSetupperSettings):
    ...


with InstrumentsSetupper(YourSettings()):
    while True:
        print("doing something useful")
        time.sleep(1)
```

Alternatively, you can use the `setup()` and `teardown()` methods instead of a context manager:

```python
current_setupper = InstrumentsSetupper(YourSettings())
current_setupper.setup()
try:
    while True:
        print("doing something useful")
        time.sleep(1)
finally:
    current_setupper.teardown()
```

Like bootstrappers, you can reconfigure instruments using the `configure_instrument()` and `configure_instruments()` methods.

## Advanced

If you miss some instrument, you can add your own.
Essentially, `Instrument` is just a class with some abstractmethods.
Every instrument uses some config, so that's first thing, you have to define.

```python
from microbootstrap.instruments.base import BaseInstrumentConfig


class MyInstrumentConfig(BaseInstrumentConfig):
    your_string_parameter: str
    your_list_parameter: list
```

Next, you can create an instrument class that inherits from `Instrument` and accepts your configuration as a generic parameter.

```python
from microbootstrap.instruments.base import Instrument


class MyInstrument(Instrument[MyInstrumentConfig]):
    instrument_name: str
    ready_condition: str

    def is_ready(self) -> bool:
        pass

    def teardown(self) -> None:
        pass

    def bootstrap(self) -> None:
        pass

    @classmethod
    def get_config_type(cls) -> type[MyInstrumentConfig]:
        return MyInstrumentConfig
```

Now, you can define the behavior of your instrument.

Attributes:

- `instrument_name` - This will be displayed in your console during bootstrap.
- `ready_condition` - This will be displayed in your console during bootstrap if the instrument is not ready.

Methods:

- `is_ready` - This defines the readiness of the instrument for bootstrapping, based on its configuration values. This is required.
- `teardown` - This allows for a graceful shutdown of the instrument during application shutdown. This is not required.
- `bootstrap` - This is the main logic of the instrument. This is not required.

Once you have the framework of the instrument, you can adapt it for any existing framework. For instance, let's adapt it for litestar.

```python
import litestar

from microbootstrap.bootstrappers.litestar import LitestarBootstrapper

@LitestarBootstrapper.use_instrument()
class LitestarMyInstrument(MyInstrument):
    def bootstrap_before(self) -> dict[str, typing.Any]:
        pass

    def bootstrap_after(self, application: litestar.Litestar) -> dict[str, typing.Any]:
        pass
```

To bind the instrument to a bootstrapper, use the `.use_instrument` decorator.

To add extra parameters to the application, you can use:

- `bootstrap_before` - This adds arguments to the application configuration before creation.
- `bootstrap_after` - This adds arguments to the application after creation.

Afterwards, you can use your instrument during the bootstrap process.

```python
import litestar

from microbootstrap.bootstrappers.litestar import LitestarBootstrapper
from microbootstrap import SentryConfig, OpentelemetryConfig

from your_app import MyInstrumentConfig


application: litestar.Litestar = (
    LitestarBootstrapper(settings)
    .configure_instrument(
        MyInstrumentConfig(
            your_string_parameter="very-nice-parameter",
            your_list_parameter=["very-special-list"],
        )
    )
    .bootstrap()
)
```

Alternatively, you can fill these parameters within your main settings object.

```python
from microbootstrap import LitestarSettings
from microbootstrap.bootstrappers.litestar import LitestarBootstrapper

from your_app import MyInstrumentConfig


class YourSettings(LitestarSettings, MyInstrumentConfig):
    your_string_parameter: str = "very-nice-parameter"
    your_list_parameter: list = ["very-special-list"]

settings = YourSettings()

application: litestar.Litestar = LitestarBootstrapper(settings).bootstrap()
```
