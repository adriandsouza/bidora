"""Run inside backend: uv run python ../scripts/benchmark.py --runs 3.
Outputs measured JSON, never sample performance claims. Hosted is tested only with a key.
"""

import argparse
import asyncio
import json
import statistics
import time

from app.ai.providers.clients import HostedProvider, OllamaProvider
from app.ai.search.schemas import SearchIntent
from app.core.config import settings


async def main(runs):
    results = []
    providers = [("local", OllamaProvider())]
    if settings.hosted_api_key:
        providers.append(("hosted", HostedProvider()))
    for name, provider in providers:
        for query in [
            "Red leather sofa under 50k",
            "Wireless headphones below 10000",
            "Auctions ending soon under 20000",
        ]:
            timings = []
            errors = []
            valid = 0
            for _ in range(runs):
                start = time.perf_counter()
                try:
                    raw = await provider.generate(
                        "Extract INR marketplace search parameters: " + query,
                        SearchIntent.model_json_schema(),
                    )
                    SearchIntent.model_validate_json(raw)
                    valid += 1
                except Exception as error:
                    errors.append(type(error).__name__)
                timings.append(time.perf_counter() - start)
            results.append(
                {
                    "provider": name,
                    "query": query,
                    "runs": runs,
                    "valid_schema_responses": valid,
                    "seconds": timings,
                    "median_seconds": statistics.median(timings),
                    "errors": errors,
                }
            )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("runs must be positive")
    asyncio.run(main(args.runs))
