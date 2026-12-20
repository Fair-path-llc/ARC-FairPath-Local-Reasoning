"""ARC — Action & Reasoning Core.

Importing this package used to call ``setup_logging()`` as an import-time side
effect, which created ``~/arc/workspace/agent.log`` (and the directories above
it) for *any* import, including ``import src.agent.schema``. Logging is now set
up explicitly by entry points via :func:`src.logger.setup_logging`.
"""

from src.logger import LoggingConfig, setup_logging

__all__ = ["LoggingConfig", "setup_logging"]
