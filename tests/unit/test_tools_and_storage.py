from __future__ import annotations

import io
from unittest.mock import MagicMock

import pytest

from app.ingestion.storage.s3 import S3ObjectStorage
from app.observability.metrics import MetricsRegistry
from app.services.cache import CacheService
from app.tools.base import ToolValidationError
from app.tools.calculator import CalculatorTool


def test_calculator_valid_and_unsafe_expressions() -> None:
    assert CalculatorTool.evaluate_expression("(10 + 5) * 2 / 3") == pytest.approx(10.0)
    assert CalculatorTool.evaluate_expression("round(10.456, 2)") == pytest.approx(10.46)

    with pytest.raises(ToolValidationError):
        CalculatorTool.evaluate_expression("__import__('os').system('whoami')")

    with pytest.raises(ToolValidationError):
        CalculatorTool.evaluate_expression("10 / 0")

    with pytest.raises(ToolValidationError):
        CalculatorTool.evaluate_expression("2 ** 10000")


@pytest.mark.asyncio
async def test_s3_object_storage_roundtrip() -> None:
    mock_client = MagicMock()
    mock_client.get_object.return_value = {"Body": io.BytesIO(b"hello s3")}
    storage = S3ObjectStorage(bucket="copilot-bucket", client=mock_client)

    uri = await storage.save("tenant-1/doc.txt", b"hello s3")
    assert uri == "s3://copilot-bucket/tenants/tenant-1/doc.txt"
    mock_client.put_object.assert_called_once()

    data = await storage.read(uri)
    assert data == b"hello s3"
    assert await storage.exists(uri) is True

    await storage.delete(uri)
    mock_client.delete_object.assert_called_once()

    with pytest.raises(ValueError):
        await storage.read("s3://other-bucket/tenants/doc.txt")


@pytest.mark.asyncio
async def test_cache_service_memory_fallback() -> None:
    cache = CacheService(redis_url=None, default_ttl_seconds=60)
    assert await cache.get_json("missing") is None
    await cache.set_json("tenant:1:key", {"ok": True})
    assert await cache.get_json("tenant:1:key") == {"ok": True}
    stats = cache.stats()
    assert stats["backend"] == "memory"
    assert stats["hits"] == 1
    assert stats["misses"] == 1


def test_metrics_registry_snapshot_and_prometheus() -> None:
    registry = MetricsRegistry()
    registry.record_http_request(200, 25.0)
    registry.record_http_request(500, 120.0)
    registry.record_retrieval_latency(18.5)
    registry.record_llm_usage(latency_ms=42.0, prompt_tokens=1000, completion_tokens=500)
    registry.record_tool_call("sql_analytics", "success")

    snap = registry.snapshot()
    assert snap["requests"]["total"] == 2
    assert snap["requests"]["errors_total"] == 1
    assert snap["tokens_and_cost"]["total_tokens"] == 1500
    assert snap["tokens_and_cost"]["estimated_cost_usd"] > 0

    prom = registry.to_prometheus()
    assert "copilot_requests_total 2" in prom
    assert "copilot_tokens_total 1500" in prom
