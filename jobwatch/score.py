"""Optional resume match score (0-100).

Explainable on purpose: it counts which skills from a fixed vocabulary appear
in both the resume and the job text. With no resume file, scoring is off.
Swap this for an LLM scorer later if wanted; the interface is score(job) -> (int, [skills]).
"""
from __future__ import annotations

import os
import re

from .models import Job

SKILLS = [
    "java", "kotlin", "go", "golang", "python", "rust", "c++", "scala", "node.js", "typescript",
    "spring", "django", "fastapi", "grpc", "rest", "graphql", "microservices",
    "distributed systems", "system design", "kafka", "rabbitmq", "redis", "postgres",
    "postgresql", "mysql", "cassandra", "dynamodb", "mongodb", "elasticsearch", "spark",
    "aws", "gcp", "azure", "kubernetes", "docker", "terraform", "helm", "ansible", "linux",
    "ci/cd", "jenkins", "github actions", "prometheus", "grafana", "opentelemetry",
    "observability", "sre", "on-call", "incident", "networking", "load balancing", "caching",
    "concurrency", "scalability", "high availability", "llm", "inference", "gpu", "ml",
    "machine learning", "vector database", "rag", "agents",
]


def _has(text: str, skill: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])", text) is not None


class Scorer:
    def __init__(self, resume_path: str | None):
        self.resume = ""
        if resume_path and os.path.exists(resume_path):
            with open(resume_path, encoding="utf-8", errors="ignore") as f:
                self.resume = f.read().lower()
        self.resume_skills = {s for s in SKILLS if self.resume and _has(self.resume, s)}

    @property
    def enabled(self) -> bool:
        return bool(self.resume_skills)

    def score(self, job: Job) -> tuple[int | None, list[str]]:
        if not self.enabled:
            return None, []
        text = f"{job.title} {job.description}".lower()
        wanted = {s for s in SKILLS if _has(text, s)}
        if not wanted:
            return None, []
        hit = sorted(wanted & self.resume_skills)
        return round(100 * len(hit) / len(wanted)), hit
