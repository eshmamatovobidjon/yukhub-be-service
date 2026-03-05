import asyncio
import logging

import asyncpg

from app.config import settings

logger = logging.getLogger(__name__)


async def start_listener(broadcast_fn) -> None:
    """
    Long-running background task.
    Connects via raw asyncpg to LISTEN on 'new_cargo_post' channel.
    On each NOTIFY it calls broadcast_fn(payload_text).
    Reconnects automatically on failure.
    """
    while True:
        conn: asyncpg.Connection | None = None
        try:
            conn = await asyncpg.connect(settings.DATABASE_URL_RAW)
            logger.info("pg_notify listener connected")

            def _on_notify(
                connection: asyncpg.Connection,
                pid: int,
                channel: str,
                payload: str,
            ) -> None:
                broadcast_fn(payload)

            await conn.add_listener("new_cargo_post", _on_notify)

            # Keep the connection alive
            while True:
                await asyncio.sleep(5)

        except asyncio.CancelledError:
            logger.info("pg_notify listener cancelled")
            break
        except Exception as exc:
            logger.error(
                "pg_notify listener error: %s. Reconnecting in 5s…", exc)
            await asyncio.sleep(5)
        finally:
            if conn and not conn.is_closed():
                try:
                    await conn.close()
                except Exception:
                    pass
