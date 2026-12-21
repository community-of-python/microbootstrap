from __future__ import annotations
import copy
import dataclasses
import logging
import logging.handlers
import sys
import time
import typing
import urllib.parse

import orjson
import pydantic
import structlog
import typing_extensions
from opentelemetry import trace

from microbootstrap.instruments.base import BaseInstrumentConfig, Instrument


if typing.TYPE_CHECKING:
    import fastapi
    import litestar
    from structlog.typing import EventDict, WrappedLogger


ScopeType = typing.MutableMapping[str, typing.Any]

access_logger: typing.Final = structlog.get_logger("api.access")


def make_path_with_query_string(scope: ScopeType) -> str:
    path_with_query_string: typing.Final = urllib.parse.quote(scope["path"])
    if scope["query_string"]:
        return f"{path_with_query_string}?{scope['query_string'].decode('ascii')}"
    return path_with_query_string


def fill_log_message(
    log_level: str,
    request: litestar.Request[typing.Any, typing.Any, typing.Any] | fastapi.Request,
    status_code: int,
    start_time: int,
) -> None:
    process_time: typing.Final = time.perf_counter_ns() - start_time
    url_with_query: typing.Final = make_path_with_query_string(typing.cast("ScopeType", request.scope))
    client_host: typing.Final = request.client.host if request.client is not None else None
    client_port: typing.Final = request.client.port if request.client is not None else None
    http_method: typing.Final = request.method
    http_version: typing.Final = request.scope["http_version"]
    log_on_correct_level: typing.Final = getattr(access_logger, log_level)
    log_on_correct_level(
        f"{http_method} {url_with_query}",
        http={
            "url": url_with_query,
            "status_code": status_code,
            "method": http_method,
            "version": http_version,
        },
        network={"client": {"ip": client_host, "port": client_port}},
        duration=process_time,
    )


def tracer_injection(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    current_span = trace.get_current_span()
    if not current_span.is_recording():
        event_dict["tracing"] = {}
        return event_dict

    current_span_context = current_span.get_span_context()
    event_dict["tracing"] = {
        "span_id": trace.format_span_id(current_span_context.span_id),
        "trace_id": trace.format_trace_id(current_span_context.trace_id),
    }
    return event_dict


STRUCTLOG_PRE_CHAIN_PROCESSORS: typing.Final[list[typing.Any]] = [
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    tracer_injection,
    structlog.stdlib.PositionalArgumentsFormatter(),
    structlog.processors.StackInfoRenderer(),
    structlog.processors.format_exc_info,
    structlog.processors.UnicodeDecoder(),
]


def _serialize_log_with_orjson_to_string(value: typing.Any, **kwargs: typing.Any) -> str:  # noqa: ANN401
    return orjson.dumps(value, **kwargs).decode()


STRUCTLOG_FORMATTER_PROCESSOR: typing.Final = structlog.processors.JSONRenderer(
    serializer=_serialize_log_with_orjson_to_string
)

_FAKER_STDLIB_LOGGER = logging.getLogger("microbootstrap.structlog")
_FAKER_STDLIB_LOGGER.propagate = False
_FAKER_STDLIB_LOGGER.addHandler(logging.NullHandler())


def redirect_json_log_to_stdlib(_: WrappedLogger, __: str, event_dict: EventDict) -> EventDict:
    __tracebackhide__ = True
    getattr(_FAKER_STDLIB_LOGGER, event_dict["level"])(
        STRUCTLOG_FORMATTER_PROCESSOR(_, __, event_dict),
        exc_info=event_dict.get("exc_info", bool(event_dict.get("exception", False))),
    )
    return event_dict


class MemoryLoggerFactory(structlog.stdlib.LoggerFactory):
    def __init__(
        self,
        *args: typing.Any,  # noqa: ANN401
        logging_buffer_capacity: int,
        logging_flush_level: int,
        logging_log_level: int,
        log_stream: typing.Any = sys.stdout,  # noqa: ANN401
        **kwargs: typing.Any,  # noqa: ANN401
    ) -> None:
        super().__init__(*args, **kwargs)
        self.logging_buffer_capacity = logging_buffer_capacity
        self.logging_flush_level = logging_flush_level
        self.logging_log_level = logging_log_level
        self.log_stream = log_stream

    def __call__(self, *args: typing.Any) -> logging.Logger:  # noqa: ANN401
        logger: typing.Final = super().__call__(*args)
        stream_handler: typing.Final = logging.StreamHandler(stream=self.log_stream)
        handler: typing.Final = logging.handlers.MemoryHandler(
            capacity=self.logging_buffer_capacity,
            flushLevel=self.logging_flush_level,
            target=stream_handler,
        )
        logger.addHandler(handler)
        logger.setLevel(self.logging_log_level)
        logger.propagate = False
        return logger


class LoggingConfig(BaseInstrumentConfig):
    service_debug: bool = True

    logging_log_level: int = logging.INFO
    logging_flush_level: int = logging.ERROR
    logging_buffer_capacity: int = 10
    logging_debug_traceback_show_locals: bool = False
    logging_extra_processors: list[typing.Any] = pydantic.Field(default_factory=list)
    logging_unset_handlers: list[str] = pydantic.Field(
        default_factory=lambda: ["uvicorn", "uvicorn.access"],
    )
    logging_exclude_endpoints: list[str] = pydantic.Field(default_factory=lambda: ["/health/", "/metrics"])
    logging_turn_off_middleware: bool = False
    logging_timestamper_extra_params: dict[str, typing.Any] = pydantic.Field(
        default_factory=lambda: {"fmt": "%Y-%m-%d %H:%M:%S"}
    )

    @pydantic.model_validator(mode="after")
    def remove_trailing_slashes_from_logging_exclude_endpoints(self) -> typing_extensions.Self:
        self.logging_exclude_endpoints = [
            one_endpoint.removesuffix("/") for one_endpoint in self.logging_exclude_endpoints
        ]
        return self


class LoggingInstrument(Instrument[LoggingConfig]):
    instrument_name = "Logging"
    ready_condition = "Always ready"

    def is_ready(self) -> bool:
        return True

    def teardown(self) -> None:
        structlog.reset_defaults()

    def _unset_handlers(self) -> None:
        for unset_handlers_logger in self.instrument_config.logging_unset_handlers:
            logging.getLogger(unset_handlers_logger).handlers = []

    @property
    def _timestamper_processor(self) -> structlog.processors.TimeStamper:
        return structlog.processors.TimeStamper(**self.instrument_config.logging_timestamper_extra_params)

    def _configure_structlog_loggers(self) -> None:
        if self.instrument_config.service_debug:
            processors = structlog.get_config()["processors"]
            structlog.configure(
                processors=[
                    *processors[:-1],
                    redirect_json_log_to_stdlib,  # ensure log is sent to Sentry
                    self._configure_debug_renderer(processors[-1]),
                ]
            )
            return
        structlog.configure(
            processors=[
                structlog.stdlib.filter_by_level,
                *STRUCTLOG_PRE_CHAIN_PROCESSORS,
                self._timestamper_processor,
                *self.instrument_config.logging_extra_processors,
                STRUCTLOG_FORMATTER_PROCESSOR,
            ],
            context_class=dict,
            logger_factory=MemoryLoggerFactory(
                logging_buffer_capacity=self.instrument_config.logging_buffer_capacity,
                logging_flush_level=self.instrument_config.logging_flush_level,
                logging_log_level=self.instrument_config.logging_log_level,
            ),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )

    def _configure_debug_renderer(self, renderer: structlog.typing.Processor) -> structlog.typing.Processor:
        if not isinstance(renderer, structlog.dev.ConsoleRenderer):
            return renderer

        # structlog exposed the public property in 25.5.
        has_public_formatter = hasattr(renderer, "exception_formatter")
        formatter = renderer.exception_formatter if has_public_formatter else renderer._exception_formatter  # noqa: SLF001
        if not isinstance(formatter, structlog.dev.RichTracebackFormatter):
            return renderer

        renderer = copy.copy(renderer)
        formatter = dataclasses.replace(
            formatter, show_locals=self.instrument_config.logging_debug_traceback_show_locals
        )
        if has_public_formatter:
            renderer.exception_formatter = formatter
        else:
            renderer._exception_formatter = formatter  # noqa: SLF001
        return renderer

    def _configure_foreign_loggers(self) -> None:
        root_logger: typing.Final = logging.getLogger()
        stream_handler: typing.Final = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(
            structlog.stdlib.ProcessorFormatter(
                foreign_pre_chain=structlog.get_config()["processors"][:-1],
                processors=[
                    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    structlog.get_config()["processors"][-1],
                ],
                logger=root_logger,
            )
            if self.instrument_config.service_debug
            else structlog.stdlib.ProcessorFormatter(
                foreign_pre_chain=[
                    *STRUCTLOG_PRE_CHAIN_PROCESSORS,
                    self._timestamper_processor,
                    *self.instrument_config.logging_extra_processors,
                ],
                processors=[
                    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    STRUCTLOG_FORMATTER_PROCESSOR,
                ],
                logger=root_logger,
            )
        )
        root_logger.addHandler(stream_handler)
        root_logger.setLevel(self.instrument_config.logging_log_level)

    def bootstrap(self) -> None:
        self._unset_handlers()
        self._configure_structlog_loggers()
        self._configure_foreign_loggers()

    @classmethod
    def get_config_type(cls) -> type[LoggingConfig]:
        return LoggingConfig
