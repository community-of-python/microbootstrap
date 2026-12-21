import logging
import typing
from io import StringIO
from unittest import mock

import fastapi
import litestar
import pytest
import structlog
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient as FastAPITestClient
from faststream.redis import RedisBroker, TestRedisBroker
from litestar.testing import TestClient as LitestarTestClient
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from structlog.typing import EventDict, WrappedLogger

from microbootstrap import LoggingConfig
from microbootstrap.bootstrappers.fastapi import FastApiBootstrapper, FastApiLoggingInstrument
from microbootstrap.bootstrappers.faststream import FastStreamBootstrapper
from microbootstrap.bootstrappers.litestar import LitestarBootstrapper, LitestarLoggingInstrument
from microbootstrap.config.faststream import FastStreamConfig
from microbootstrap.config.litestar import LitestarConfig
from microbootstrap.instruments.logging_instrument import LoggingInstrument, MemoryLoggerFactory
from microbootstrap.settings import FastApiSettings, FastStreamSettings, LitestarSettings


TRACEBACK_LOCAL_MARKER = "traceback-local-marker"


def test_logging_is_ready(minimal_logging_config: LoggingConfig) -> None:
    logging_instrument: typing.Final = LoggingInstrument(minimal_logging_config)
    assert logging_instrument.is_ready()


def test_logging_bootstrap_is_not_ready(minimal_logging_config: LoggingConfig) -> None:
    minimal_logging_config.service_debug = True
    logging_instrument: typing.Final = LoggingInstrument(minimal_logging_config)
    assert logging_instrument.bootstrap_before() == {}


def test_logging_bootstrap_after(
    default_litestar_app: litestar.Litestar,
    minimal_logging_config: LoggingConfig,
) -> None:
    logging_instrument: typing.Final = LoggingInstrument(minimal_logging_config)
    assert logging_instrument.bootstrap_after(default_litestar_app) == default_litestar_app


def test_logging_teardown(
    minimal_logging_config: LoggingConfig,
) -> None:
    logging_instrument: typing.Final = LoggingInstrument(minimal_logging_config)
    assert logging_instrument.teardown() is None  # type: ignore[func-returns-value]


def test_litestar_logging_bootstrap(minimal_logging_config: LoggingConfig) -> None:
    logging_instrument: typing.Final = LitestarLoggingInstrument(minimal_logging_config)
    logging_instrument.bootstrap()
    bootstrap_result: typing.Final = logging_instrument.bootstrap_before()
    assert "middleware" in bootstrap_result
    assert isinstance(bootstrap_result["middleware"], list)
    assert len(bootstrap_result["middleware"]) == 1


def test_litestar_logging_bootstrap_working(
    monkeypatch: pytest.MonkeyPatch, minimal_logging_config: LoggingConfig
) -> None:
    logging_instrument: typing.Final = LitestarLoggingInstrument(minimal_logging_config)

    @litestar.get("/test-handler")
    async def error_handler() -> str:
        return "Ok"

    logging_instrument.bootstrap()
    litestar_application: typing.Final = litestar.Litestar(
        route_handlers=[error_handler],
        **logging_instrument.bootstrap_before(),
    )
    monkeypatch.setattr("microbootstrap.middlewares.litestar.fill_log_message", fill_log_mock := mock.Mock())

    with LitestarTestClient(app=litestar_application) as test_client:
        test_client.get("/test-handler?test-query=1")
        test_client.get("/test-handler")

    assert fill_log_mock.call_count == 2  # noqa: PLR2004


def test_litestar_logging_bootstrap_ignores_health(
    monkeypatch: pytest.MonkeyPatch, minimal_logging_config: LoggingConfig
) -> None:
    logging_instrument: typing.Final = LitestarLoggingInstrument(minimal_logging_config)
    logging_instrument.bootstrap()
    litestar_application: typing.Final = litestar.Litestar(**logging_instrument.bootstrap_before())
    monkeypatch.setattr("microbootstrap.middlewares.litestar.fill_log_message", fill_log_mock := mock.Mock())

    with LitestarTestClient(app=litestar_application) as test_client:
        test_client.get("/health")

    assert fill_log_mock.call_count == 0


def test_litestar_logging_bootstrap_tracer_injection(minimal_logging_config: LoggingConfig) -> None:
    trace.set_tracer_provider(TracerProvider())
    tracer = trace.get_tracer(__name__)
    span_processor = SimpleSpanProcessor(ConsoleSpanExporter())
    trace.get_tracer_provider().add_span_processor(span_processor)  # type: ignore[attr-defined]
    logging_instrument: typing.Final = LitestarLoggingInstrument(minimal_logging_config)

    @litestar.get("/test-handler")
    async def test_handler() -> str:
        return "Ok"

    logging_instrument.bootstrap()
    litestar_application: typing.Final = litestar.Litestar(
        route_handlers=[test_handler],
        **logging_instrument.bootstrap_before(),
    )
    with tracer.start_as_current_span("my_fake_span") as span:
        # Do some fake work inside the span
        span.set_attribute("example_attribute", "value")
        span.add_event("example_event", {"event_attr": 1})
        with LitestarTestClient(app=litestar_application) as test_client:
            test_client.get("/test-handler")


def test_memory_logger_factory_info() -> None:
    test_capacity: typing.Final = 10
    test_flush_level: typing.Final = logging.ERROR
    test_stream: typing.Final = StringIO()

    logger_factory: typing.Final = MemoryLoggerFactory(
        logging_buffer_capacity=test_capacity,
        logging_flush_level=test_flush_level,
        logging_log_level=logging.INFO,
        log_stream=test_stream,
    )
    test_logger: typing.Final = logger_factory()
    test_message: typing.Final = "test message"

    for current_log_index in range(test_capacity):
        test_logger.info(test_message)
        log_contents = test_stream.getvalue()
        if current_log_index == test_capacity - 1:
            assert test_message in log_contents
        else:
            assert not log_contents


def test_memory_logger_factory_error() -> None:
    test_capacity: typing.Final = 10
    test_flush_level: typing.Final = logging.ERROR
    test_stream: typing.Final = StringIO()

    logger_factory: typing.Final = MemoryLoggerFactory(
        logging_buffer_capacity=test_capacity,
        logging_flush_level=test_flush_level,
        logging_log_level=logging.INFO,
        log_stream=test_stream,
    )
    test_logger: typing.Final = logger_factory()
    error_message: typing.Final = "error message"
    test_logger.error(error_message)
    assert error_message in test_stream.getvalue()


def test_fastapi_logging_bootstrap_working(
    monkeypatch: pytest.MonkeyPatch, minimal_logging_config: LoggingConfig
) -> None:
    fastapi_application: typing.Final = fastapi.FastAPI()

    @fastapi_application.get("/test-handler")
    async def test_handler() -> str:
        return "Ok"

    logging_instrument: typing.Final = FastApiLoggingInstrument(minimal_logging_config)
    logging_instrument.bootstrap()
    logging_instrument.bootstrap_after(fastapi_application)
    monkeypatch.setattr("microbootstrap.middlewares.fastapi.fill_log_message", fill_log_mock := mock.Mock())

    with FastAPITestClient(app=fastapi_application) as test_client:
        test_client.get("/test-handler?test-query=1")
        test_client.get("/test-handler")

    assert fill_log_mock.call_count == 2  # noqa: PLR2004


def test_fastapi_logging_bootstrap_propagates_unhandled_exception(
    monkeypatch: pytest.MonkeyPatch,
    minimal_logging_config: LoggingConfig,
) -> None:
    fastapi_application: typing.Final = fastapi.FastAPI()

    @fastapi_application.get("/test-error-handler")
    async def test_error_handler() -> None:
        raise RuntimeError("test error")

    @fastapi_application.exception_handler(Exception)
    async def handle_exception(_request: fastapi.Request, exception: Exception) -> JSONResponse:
        return JSONResponse(status_code=418, content={"detail": str(exception)})

    logging_instrument: typing.Final = FastApiLoggingInstrument(minimal_logging_config)
    logging_instrument.bootstrap()
    logging_instrument.bootstrap_after(fastapi_application)
    monkeypatch.setattr("microbootstrap.middlewares.fastapi.fill_log_message", fill_log_mock := mock.Mock())

    with FastAPITestClient(app=fastapi_application, raise_server_exceptions=False) as test_client:
        response: typing.Final = test_client.get("/test-error-handler")

    assert response.status_code == 418  # noqa: PLR2004
    assert response.json() == {"detail": "test error"}
    fill_log_mock.assert_not_called()


def test_fastapi_logging_bootstrap_ignores_health(
    monkeypatch: pytest.MonkeyPatch, minimal_logging_config: LoggingConfig
) -> None:
    fastapi_application: typing.Final = fastapi.FastAPI()
    logging_instrument: typing.Final = FastApiLoggingInstrument(minimal_logging_config)
    logging_instrument.bootstrap()
    logging_instrument.bootstrap_after(fastapi_application)
    monkeypatch.setattr("microbootstrap.middlewares.fastapi.fill_log_message", fill_log_mock := mock.Mock())

    with FastAPITestClient(app=fastapi_application) as test_client:
        test_client.get("/health")

    assert fill_log_mock.call_count == 0


@pytest.mark.parametrize("logging_options", [{}, {"logging_debug_traceback_show_locals": True}])
@pytest.mark.parametrize("use_stdlib", [False, True])
@pytest.mark.parametrize("legacy_formatter", [False, True])
def test_debug_traceback_locals(
    logging_options: dict[str, bool],
    use_stdlib: bool,
    legacy_formatter: bool,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = structlog.get_config()
    structlog.reset_defaults()
    if legacy_formatter:
        monkeypatch.delattr(structlog.dev.ConsoleRenderer, "exception_formatter", raising=False)
    monkeypatch.setattr(logging.getLogger(), "handlers", [])
    monkeypatch.setattr(logging.getLogger(), "level", logging.INFO)
    instrument = LoggingInstrument(LoggingConfig(**logging_options))
    logger = logging.getLogger(__name__) if use_stdlib else structlog.get_logger(__name__)

    def fail_with_local(local_value: str) -> None:
        if local_value:
            raise RuntimeError("request failed")

    try:
        instrument.bootstrap()
        try:
            fail_with_local(TRACEBACK_LOCAL_MARKER)
        except RuntimeError:
            logger.exception("Handling failure")
    finally:
        structlog.configure(**config)

    output = capsys.readouterr().out
    assert "RuntimeError:" in output
    assert "request failed" in output
    assert "fail_with_local" in output
    assert (TRACEBACK_LOCAL_MARKER in output) is bool(logging_options)


@pytest.mark.parametrize(
    "renderer",
    [
        structlog.dev.ConsoleRenderer(exception_formatter=structlog.dev.plain_traceback),
        structlog.processors.JSONRenderer(),
    ],
)
def test_debug_logging_preserves_other_renderers(
    renderer: structlog.typing.Processor, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = structlog.get_config()
    monkeypatch.setattr(logging.getLogger(), "handlers", [])
    monkeypatch.setattr(logging.getLogger(), "level", logging.INFO)
    structlog.configure(processors=[renderer])

    try:
        LoggingInstrument(LoggingConfig()).bootstrap()
        assert structlog.get_config()["processors"][-1] is renderer
    finally:
        structlog.configure(**config)


class TestForeignLogs:
    def test_extra_processors_apply_to_foreign_loggers_in_non_debug_mode(
        self,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def add_extra_field(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
            event_dict["processor_marker"] = "from-extra-processor"
            return event_dict

        root_logger = logging.getLogger()
        monkeypatch.setattr(root_logger, "handlers", [])
        foreign_logger = logging.getLogger("foreign-extra-processors")
        monkeypatch.setattr(foreign_logger, "handlers", [])
        monkeypatch.setattr(foreign_logger, "propagate", True)

        logging_instrument = LoggingInstrument(
            LoggingConfig(
                service_debug=False,
                logging_buffer_capacity=0,
                logging_extra_processors=[add_extra_field],
            )
        )
        logging_instrument.bootstrap()

        foreign_logger.info("said hi")

        stdout = capsys.readouterr().out
        assert '"event":"said hi"' in stdout
        assert '"processor_marker":"from-extra-processor"' in stdout

    def test_litestar(self, capsys: pytest.CaptureFixture[str]) -> None:
        logger = logging.getLogger()

        @litestar.get()
        async def greet() -> str:
            logger.info("said hi")
            return "hi"

        application = (
            LitestarBootstrapper(LitestarSettings(service_debug=False, logging_buffer_capacity=0))
            .configure_application(LitestarConfig(route_handlers=[greet]))
            .bootstrap()
        )
        with LitestarTestClient(application) as test_client:
            test_client.get("/")

        stdout = capsys.readouterr().out
        assert '{"event":"said hi","level":"info","logger":"root"' in stdout
        assert stdout.count("said hi") == 1

    def test_fastapi(self, capsys: pytest.CaptureFixture[str]) -> None:
        logger = logging.getLogger()
        application = FastApiBootstrapper(FastApiSettings(service_debug=False, logging_buffer_capacity=0)).bootstrap()

        @application.get("/")
        async def greet() -> str:
            logger.info("said hi")
            return "hi"

        with FastAPITestClient(application) as test_client:
            test_client.get("/")

        stdout = capsys.readouterr().out
        assert '{"event":"said hi","level":"info","logger":"root"' in stdout
        assert stdout.count("said hi") == 1

    async def test_faststream(self, capsys: pytest.CaptureFixture[str]) -> None:
        logger = logging.getLogger()
        broker = RedisBroker()

        @broker.subscriber("greetings")
        async def greet() -> None:
            logger.info("said hi")

        (
            FastStreamBootstrapper(FastStreamSettings(service_debug=False, logging_buffer_capacity=0))
            .configure_application(FastStreamConfig(broker=broker))
            .bootstrap()
        )

        async with TestRedisBroker(broker):
            await broker.publish(message="hello", channel="greetings")

        stdout = capsys.readouterr().out
        assert '{"event":"said hi","level":"info","logger":"root"' in stdout
        assert stdout.count("said hi") == 1
