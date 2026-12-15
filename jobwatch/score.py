"""Match score (0-100) between a job and your skills profile.

Explainable on purpose: it finds which known skills a posting asks for and
checks how many of them are in your profile, weighted by how strong you are
in each (core = 3, strong = 2, familiar = 1). A title that names one of your
core skills gets a small bonus.

The profile is a TOML file kept out of the repo (see profile.example.toml).
With no profile, a plain-text resume works too: every skill found in it
counts as "strong". With neither, scoring is off.
"""
from __future__ import annotations

import os
import re

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None

from .models import Job

# Skills the scorer can recognise in a posting. Synonyms map to one name.
SKILLS = {
    "go": ["go", "golang"], "python": ["python"], "java": ["java"], "kotlin": ["kotlin"],
    "rust": ["rust"], "c++": ["c++"], "scala": ["scala"], "node.js": ["node.js", "nodejs"],
    "typescript": ["typescript"], "spring": ["spring", "spring boot"], "django": ["django"],
    "fastapi": ["fastapi"], "grpc": ["grpc"], "rest apis": ["rest", "restful", "rest api", "rest apis"],
    "graphql": ["graphql"], "microservices": ["microservices", "microservice"],
    "distributed systems": ["distributed systems", "distributed system"],
    "system design": ["system design"], "kafka": ["kafka"], "rabbitmq": ["rabbitmq"],
    "redis": ["redis", "valkey"], "postgresql": ["postgres", "postgresql"], "mysql": ["mysql"],
    "cassandra": ["cassandra"], "dynamodb": ["dynamodb"], "mongodb": ["mongodb"],
    "elasticsearch": ["elasticsearch", "opensearch"], "etcd": ["etcd"], "spark": ["spark"],
    "aws": ["aws", "amazon web services", "ec2", "s3", "lambda"], "gcp": ["gcp", "google cloud"],
    "azure": ["azure"], "ibm cloud": ["ibm cloud"],
    "kubernetes": ["kubernetes", "k8s"], "kubernetes operators": [
        "kubernetes operator", "kubernetes operators", "operator pattern", "custom controllers",
        "custom controller", "controller-runtime", "client-go", "crd", "crds",
        "custom resource definitions", "kubebuilder", "operator sdk"],
    "control plane": ["control plane", "control-plane"],
    "docker": ["docker", "containers", "containerization"], "terraform": ["terraform"],
    "helm": ["helm"], "ansible": ["ansible"], "linux": ["linux"],
    "ci/cd": ["ci/cd", "jenkins", "github actions", "gitlab ci", "argo cd", "argocd"],
    "prometheus": ["prometheus"], "grafana": ["grafana"], "opentelemetry": ["opentelemetry"],
    "observability": ["observability", "monitoring"], "sre": ["sre", "site reliability"],
    "on-call": ["on-call", "on call", "incident management", "incident response"],
    "networking": ["networking", "network engineering", "sdn", "software defined networking"],
    "bgp": ["bgp"], "vpc": ["vpc", "virtual private cloud"], "tcp/ip": ["tcp/ip", "tcp"],
    "load balancing": ["load balancing", "load balancer"], "caching": ["caching"],
    "concurrency": ["concurrency", "multithreading"], "scalability": ["scalability", "scalable"],
    "high availability": ["high availability", "fault tolerance", "failover"],
    "cloud infrastructure": ["cloud infrastructure", "infrastructure as code", "iac"],
    "llm": ["llm", "llms"], "machine learning": ["machine learning", " ml "],
}
WEIGHTS = {"core": 3, "strong": 2, "familiar": 1}
_PATS = {name: re.compile("|".join(r"(?<![a-z0-9+])" + re.escape(a.strip()) + r"(?![a-z0-9+])"
                                   for a in alts))
         for name, alts in SKILLS.items()}


def skills_in(text: str) -> set[str]:
    t = f" {text.lower()} "
    return {name for name, p in _PATS.items() if p.search(t)}


def _canon(s: str) -> str | None:
    s = s.strip().lower()
    for name, alts in SKILLS.items():
        if s == name or s in [a.strip() for a in alts]:
            return name
    return None


class Scorer:
    def __init__(self, resume_path: str | None = None, profile_path: str | None = None):
        self.weights: dict[str, int] = {}
        self.unknown: list[str] = []       # profile entries the scorer can't recognise
        if profile_path and os.path.exists(profile_path) and tomllib:
            with open(profile_path, "rb") as f:
                prof = tomllib.load(f)
            for tier, w in WEIGHTS.items():
                for s in prof.get("skills", {}).get(tier, []):
                    name = _canon(s)
                    if name is None:
                        self.unknown.append(s)
                    elif self.weights.get(name, 0) < w:
                        self.weights[name] = w
        elif resume_path and os.path.exists(resume_path):
            with open(resume_path, encoding="utf-8", errors="ignore") as f:
                self.weights = {s: 2 for s in skills_in(f.read())}
        self.core = {s for s, w in self.weights.items() if w == 3}

    @property
    def enabled(self) -> bool:
        return bool(self.weights)

    def score(self, job: Job) -> tuple[int | None, list[str]]:
        if not self.enabled:
            return None, []
        wanted = skills_in(f"{job.title} {job.description}")
        if not wanted:
            return None, []
        got = sum(self.weights.get(s, 0) for s in wanted) / (3 * len(wanted))
        bonus = 0.1 if skills_in(job.title) & self.core else 0.0
        hit = sorted((s for s in wanted if s in self.weights), key=lambda s: (-self.weights[s], s))
        return min(100, round(100 * (got + bonus))), hit
