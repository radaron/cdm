import logging

from service.util.configuration import settings


def configure_logging() -> None:
    logging.basicConfig(
        format="%(asctime)s - %(module)s - %(levelname)s - %(message)s",
        level=settings.log_level,
    )
    logging.getLogger().setLevel(settings.log_level)
    for name in (
        "CDMServer",
        "fastmcp",
        "mcp",
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
    ):
        logging.getLogger(name).setLevel(settings.log_level)


configure_logging()

logger = logging.getLogger("CDMServer")
