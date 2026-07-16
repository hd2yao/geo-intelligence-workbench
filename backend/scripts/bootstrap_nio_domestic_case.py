from __future__ import annotations

import asyncio
from pathlib import Path
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import async_session_maker, init_db
from app.services.geo_nio_domestic_case import bootstrap_nio_domestic_batch_case


async def main() -> None:
    await init_db()
    async with async_session_maker() as db:
        brand, experiment, created = await bootstrap_nio_domestic_batch_case(
            db,
            BACKEND_ROOT / "data" / "evidence",
        )
        print(
            f"brand={brand.name} experiment_id={experiment.id} "
            f"created={str(created).lower()} source=browser_native"
        )


if __name__ == "__main__":
    asyncio.run(main())
