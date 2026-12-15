# app/core/providers/face.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Protocol, Tuple

from app.core.config import settings
from app.core.storage import imm_client


@dataclass
class FaceCluster:
    cluster_id: str
    face_count: int = 0
    image_count: int = 0
    cover_uri: Optional[str] = None


@dataclass
class FaceFigure:
    figure_id: Optional[str]
    cluster_id: str
    boundary: Optional[Dict[str, Any]]


@dataclass
class FaceFile:
    uri: str
    figures: List[FaceFigure]


class FaceProvider(Protocol):
    def run_clustering(self, *, project_name: str, dataset_name: str) -> Dict[str, Any]: ...
    def list_clusters(
        self, *, project_name: str, dataset_name: str, max_clusters: int = 50
    ) -> List[FaceCluster]: ...
    def list_files_in_cluster(
        self,
        *,
        project_name: str,
        dataset_name: str,
        cluster_id: str,
        max_results_per_query: int = 100,
    ) -> Iterable[FaceFile]: ...


def _get_cluster_id(c: Dict[str, Any]) -> Optional[str]:
    return (
        c.get("ObjectId")
        or c.get("objectId")
        or c.get("FigureClusterId")
        or c.get("figureClusterId")
        or c.get("Id")
        or c.get("id")
    )


class AliyunImmFaceProvider:
    """
    English:
    Face provider backed by Alibaba Cloud IMM Figure Clustering.
    """

    def run_clustering(self, *, project_name: str, dataset_name: str) -> Dict[str, Any]:
        return imm_client.create_figure_clustering_task(project_name=project_name, dataset_name=dataset_name)

    def list_clusters(self, *, project_name: str, dataset_name: str, max_clusters: int = 50) -> List[FaceCluster]:
        clusters: List[FaceCluster] = []
        next_token = ""

        while True:
            body = imm_client.query_figure_clusters(
                project_name=project_name,
                dataset_name=dataset_name,
                next_token=next_token,
                max_results=100,
            ) or {}

            items = body.get("FigureClusters") or body.get("figureClusters") or []
            if isinstance(items, dict) and "FigureCluster" in items:
                items = items["FigureCluster"]
            if not isinstance(items, list):
                items = []

            for c in items:
                cid = _get_cluster_id(c)
                if not cid:
                    continue
                cover_uri = None
                cover = c.get("Cover") or c.get("cover") or {}
                if isinstance(cover, dict):
                    cover_uri = cover.get("URI") or cover.get("uri")

                clusters.append(
                    FaceCluster(
                        cluster_id=cid,
                        face_count=int(c.get("FaceCount") or c.get("faceCount") or 0),
                        image_count=int(c.get("ImageCount") or c.get("imageCount") or 0),
                        cover_uri=cover_uri,
                    )
                )
                if len(clusters) >= max_clusters:
                    return clusters

            next_token = body.get("NextToken") or body.get("nextToken") or ""
            if not next_token:
                break

        return clusters

    def list_files_in_cluster(
        self,
        *,
        project_name: str,
        dataset_name: str,
        cluster_id: str,
        max_results_per_query: int = 100,
    ) -> Iterable[FaceFile]:
        next_token = ""
        while True:
            body = imm_client.simple_query_files_by_cluster(
                project_name=project_name,
                dataset_name=dataset_name,
                cluster_id=cluster_id,
                next_token=next_token,
                max_results=max_results_per_query,
            ) or {}

            files = body.get("Files") or body.get("files") or []
            if isinstance(files, dict) and "File" in files:
                files = files["File"]
            if not isinstance(files, list):
                files = []

            for f in files:
                uri = f.get("URI") or f.get("uri")
                if not uri:
                    continue

                figures = f.get("Figures") or f.get("figures") or []
                if isinstance(figures, dict) and "Figure" in figures:
                    figures = figures["Figure"]
                if not isinstance(figures, list):
                    figures = []

                out_figs: List[FaceFigure] = []
                for fig in figures:
                    fig_cluster = fig.get("FigureClusterId") or fig.get("figureClusterId") or cluster_id
                    if fig_cluster != cluster_id:
                        continue
                    out_figs.append(
                        FaceFigure(
                            figure_id=fig.get("FigureId") or fig.get("figureId"),
                            cluster_id=cluster_id,
                            boundary=fig.get("Boundary") or fig.get("boundary"),
                        )
                    )

                yield FaceFile(uri=uri, figures=out_figs)

            next_token = body.get("NextToken") or body.get("nextToken") or ""
            if not next_token:
                break


def get_face_provider() -> FaceProvider:
    if settings.face_provider in ("off", "", None):
        raise ValueError("FACE_PROVIDER is OFF")

    if settings.face_provider == "aliyun_imm":
        return AliyunImmFaceProvider()

    raise ValueError(f"Unsupported FACE_PROVIDER: {settings.face_provider}")
