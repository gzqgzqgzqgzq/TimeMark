from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

if TYPE_CHECKING:
    from alibabacloud_imm20200930.client import Client as ImmClient

from app.core.config import settings


def _get_client() -> tuple[ImmClient, Any, Any]:
    """
    English: Create IMM client using AK/SK from settings.
    """
    if not settings.imm_access_key_id or not settings.imm_access_key_secret:
        raise RuntimeError("IMM AK/SK not configured (IMM_ACCESS_KEY_ID / IMM_ACCESS_KEY_SECRET).")

    try:
        from alibabacloud_imm20200930.client import Client as ImmClient
        from alibabacloud_imm20200930 import models as imm_models
        from alibabacloud_tea_util import models as util_models
        from alibabacloud_tea_openapi import models as open_api_models
    except ImportError as exc:
        raise RuntimeError("IMM requires requirements-cloud.txt") from exc

    cfg = open_api_models.Config(
        access_key_id=settings.imm_access_key_id,
        access_key_secret=settings.imm_access_key_secret,
    )
    cfg.endpoint = settings.imm_endpoint  # e.g. imm.cn-hangzhou.aliyuncs.com
    return ImmClient(cfg), imm_models, util_models.RuntimeOptions()


def _to_body(resp: Any) -> Dict[str, Any]:
    """
    English: Convert Tea SDK response to dict body safely.
    """
    from Tea.core import TeaCore

    m = TeaCore.to_map(resp) if resp is not None else {}
    body = m.get("body") or m.get("Body") or {}
    return body if isinstance(body, dict) else {}


def create_figure_clustering_task(*, project_name: str, dataset_name: str) -> Dict[str, Any]:
    """
    English: Trigger IMM face clustering task (async).
    """
    client, imm_models, runtime = _get_client()

    req = imm_models.CreateFigureClusteringTaskRequest()
    req.from_map(
        {
            "ProjectName": project_name,
            "DatasetName": dataset_name,
        }
    )
    resp = client.create_figure_clustering_task_with_options(req, runtime)
    return _to_body(resp)


def query_figure_clusters(
    *,
    project_name: str,
    dataset_name: str,
    next_token: str = "",
    max_results: int = 100,
) -> Dict[str, Any]:
    """
    English: List face clusters in dataset.
    """
    client, imm_models, runtime = _get_client()

    req = imm_models.QueryFigureClustersRequest()
    req.from_map(
        {
            "ProjectName": project_name,
            "DatasetName": dataset_name,
            "NextToken": next_token,
            "MaxResults": max_results,
        }
    )
    resp = client.query_figure_clusters_with_options(req, runtime)
    return _to_body(resp)


def simple_query_files_by_cluster(
    *,
    project_name: str,
    dataset_name: str,
    cluster_id: str,
    next_token: str = "",
    max_results: int = 100,
) -> Dict[str, Any]:
    """
    English: SimpleQuery files filtered by Figures.FigureClusterId == cluster_id.
    Return files with URI and Figures (boundaries).
    """
    max_results = max(1, min(int(max_results or 100), 100))

    client, imm_models, runtime = _get_client()

    req = imm_models.SimpleQueryRequest()
    req.from_map(
        {
            "ProjectName": project_name,
            "DatasetName": dataset_name,
            "MaxResults": max_results,
            "NextToken": next_token,
            # WithFields in this SDK supports list
            "WithFields": ["URI", "Figures"],
            # IMPORTANT: Query must be a dict (not a list) in your SDK version
            "Query": {
                "Field": "Figures.FigureClusterId",
                "Operation": "eq",
                "Value": cluster_id,
            },
        }
    )

    resp = client.simple_query_with_options(req, runtime)
    return _to_body(resp)




def delete_file_meta(*, project_name: str, dataset_name: str, uri: str) -> Dict[str, Any]:
    """
    English: Delete one IMM file meta by URI.
    Note: deleting file meta changes the corresponding face-clustering result on IMM side.
    """
    client, imm_models, runtime = _get_client()

    req = imm_models.DeleteFileMetaRequest()
    req.from_map(
        {
            "ProjectName": project_name,
            "DatasetName": dataset_name,
            "URI": uri,
        }
    )
    resp = client.delete_file_meta_with_options(req, runtime)
    return _to_body(resp)


def batch_delete_file_meta(*, project_name: str, dataset_name: str, uris: list[str]) -> Dict[str, Any]:
    """
    English: Delete a batch of IMM file meta rows by URIs.
    IMM limits batch size, so callers should chunk requests when needed.
    """
    client, imm_models, runtime = _get_client()

    req = imm_models.BatchDeleteFileMetaRequest()
    req.from_map(
        {
            "ProjectName": project_name,
            "DatasetName": dataset_name,
            "URIs": list(uris or []),
        }
    )
    resp = client.batch_delete_file_meta_with_options(req, runtime)
    return _to_body(resp)


def chunked_batch_delete_file_meta(
    *,
    project_name: str,
    dataset_name: str,
    uris: list[str],
    chunk_size: int = 100,
) -> Dict[str, Any]:
    """
    English: Best-effort helper to batch-delete IMM file meta with dedup + chunking.
    Returns a summary instead of raising on the first failed chunk.
    """
    safe_chunk_size = max(1, min(int(chunk_size or 100), 100))

    seen = set()
    unique_uris: list[str] = []
    for raw in list(uris or []):
        uri = str(raw or '').strip()
        if not uri or uri in seen:
            continue
        seen.add(uri)
        unique_uris.append(uri)

    results: list[Dict[str, Any]] = []
    failed: list[Dict[str, Any]] = []

    for i in range(0, len(unique_uris), safe_chunk_size):
        batch = unique_uris[i : i + safe_chunk_size]
        try:
            body = batch_delete_file_meta(
                project_name=project_name,
                dataset_name=dataset_name,
                uris=batch,
            )
            results.append({"uris": batch, "result": body})
        except Exception as e:
            failed.append({"uris": batch, "error": str(e)})

    return {
        "ok": len(failed) == 0,
        "requested": len(unique_uris),
        "batches": len(results) + len(failed),
        "results": results,
        "failed": failed,
    }
