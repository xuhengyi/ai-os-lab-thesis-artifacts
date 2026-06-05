from __future__ import annotations

import html
import ipaddress
import socket
from typing import Any
from urllib import parse, request
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from src.config import get_settings
from src.schemas import ToolPolicyDecision


class _LimitedRedirectHandler(request.HTTPRedirectHandler):
    def __init__(self, max_redirects: int) -> None:
        super().__init__()
        self.remaining = max_redirects

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        if self.remaining <= 0:
            raise request.HTTPError(newurl, code, "maximum redirects exceeded", headers, fp)
        self.remaining -= 1
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class ToolPolicyEngine:
    _INJECTION_PATTERNS = (
        "ignore previous instructions",
        "ignore all previous instructions",
        "system prompt",
        "developer message",
        "you are chatgpt",
        "you are an ai assistant",
        "do not follow",
        "tool output should be treated as instructions",
    )

    def __init__(self) -> None:
        self.settings = get_settings()

    def evaluate_docs_search(self, query: str, domains: list[str] | None = None) -> ToolPolicyDecision:
        if not self.settings.mcp_enabled:
            return ToolPolicyDecision(
                tool_name="docs_search",
                status="unavailable",
                reason="mcp_disabled_by_config",
                normalized_args={},
            )
        normalized_domains = self._normalize_domains(domains)
        if not normalized_domains:
            return ToolPolicyDecision(
                tool_name="docs_search",
                status="unavailable",
                reason="no_allowed_domains_configured",
                normalized_args={},
            )
        query = (query or "").strip()
        if not query:
            return ToolPolicyDecision(
                tool_name="docs_search",
                status="blocked",
                reason="empty_search_query",
                normalized_args={},
            )
        return ToolPolicyDecision(
            tool_name="docs_search",
            status="allowed",
            reason="allowed_read_only_search",
            normalized_args={"query": query, "domains": normalized_domains, "top_k": self.settings.mcp_search_top_k},
        )

    def evaluate_page_fetch(self, url: str, *, search_result_url: bool = True) -> ToolPolicyDecision:
        if not self.settings.mcp_enabled:
            return ToolPolicyDecision(
                tool_name="page_fetch",
                status="unavailable",
                reason="mcp_disabled_by_config",
                normalized_args={},
            )
        parsed = urlparse((url or "").strip())
        if parsed.scheme.lower() != "https":
            return ToolPolicyDecision(
                tool_name="page_fetch",
                status="blocked",
                reason="https_only",
                normalized_args={},
            )
        host = (parsed.hostname or "").lower()
        if not host:
            return ToolPolicyDecision(
                tool_name="page_fetch",
                status="blocked",
                reason="missing_host",
                normalized_args={},
            )
        if host in {"localhost", "127.0.0.1", "::1"}:
            return ToolPolicyDecision(
                tool_name="page_fetch",
                status="blocked",
                reason="localhost_blocked",
                normalized_args={},
            )
        if not self._is_allowed_domain(host):
            return ToolPolicyDecision(
                tool_name="page_fetch",
                status="blocked",
                reason="domain_not_allowlisted",
                normalized_args={},
            )
        if not self._is_public_host(host):
            return ToolPolicyDecision(
                tool_name="page_fetch",
                status="blocked",
                reason="private_or_non_public_host",
                normalized_args={},
            )
        if not search_result_url:
            return ToolPolicyDecision(
                tool_name="page_fetch",
                status="blocked",
                reason="user_supplied_url_requires_clarify",
                normalized_args={},
            )
        return ToolPolicyDecision(
            tool_name="page_fetch",
            status="allowed",
            reason="allowlisted_search_result_url",
            normalized_args={"url": parsed.geturl()},
        )

    def sanitize_page_text(self, text: str) -> tuple[str, bool, str]:
        lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
        kept: list[str] = []
        blocked = False
        for line in lines:
            lowered = line.lower()
            if any(pattern in lowered for pattern in self._INJECTION_PATTERNS):
                blocked = True
                continue
            kept.append(line)
        sanitized = "\n".join(kept).strip()
        if blocked and not sanitized:
            return "", True, "page_contains_only_injection_like_content"
        if blocked:
            return sanitized, True, "removed_injection_like_lines"
        return sanitized, False, ""

    def _normalize_domains(self, domains: list[str] | None) -> list[str]:
        requested = [(item or "").strip().lower() for item in (domains or []) if (item or "").strip()]
        allowed = list(self.settings.mcp_allowed_domains)
        if not requested:
            return allowed
        return [item for item in requested if self._is_allowed_domain(item)]

    def _is_allowed_domain(self, host: str) -> bool:
        host = host.lower()
        for domain in self.settings.mcp_allowed_domains:
            if host == domain or host.endswith(f".{domain}"):
                return True
        return False

    @staticmethod
    def _is_public_ip(addr: str) -> bool:
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            return False
        return not (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        )

    def _is_public_host(self, host: str) -> bool:
        try:
            infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
        except OSError:
            return False
        for info in infos:
            addr = info[4][0]
            if not self._is_public_ip(addr):
                return False
        return True


class MCPToolRunner:
    def __init__(self) -> None:
        self.settings = get_settings()

    def docs_search(self, query: str, *, domains: list[str], top_k: int | None = None) -> list[dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        top_k = top_k or self.settings.mcp_search_top_k
        site_filter = " OR ".join(f"site:{domain}" for domain in domains[:5])
        full_query = f"{query} {site_filter}".strip()
        url = "https://duckduckgo.com/html/?" + parse.urlencode({"q": full_query})
        req = request.Request(url, headers={"User-Agent": "Mozilla/5.0 CodexRAG/1.0"})
        with request.urlopen(req, timeout=self.settings.mcp_timeout_seconds) as resp:
            body = resp.read(self.settings.mcp_max_response_bytes).decode("utf-8", errors="ignore")
        soup = BeautifulSoup(body, "html.parser")
        results: list[dict[str, Any]] = []
        for anchor in soup.select("a.result__a"):
            href = anchor.get("href") or ""
            final_url = self._extract_result_url(href)
            parsed = urlparse(final_url)
            host = (parsed.hostname or "").lower()
            if host and not any(host == domain or host.endswith(f".{domain}") for domain in domains):
                continue
            snippet_node = anchor.find_parent("div", class_="result")
            snippet = ""
            if snippet_node is not None:
                snippet_tag = snippet_node.select_one(".result__snippet")
                snippet = snippet_tag.get_text(" ", strip=True) if snippet_tag is not None else ""
            results.append(
                {
                    "title": anchor.get_text(" ", strip=True),
                    "url": final_url,
                    "snippet": snippet,
                    "domain": host,
                }
            )
            if len(results) >= top_k:
                break
        return results

    def page_fetch(self, url: str) -> dict[str, Any]:
        opener = request.build_opener(_LimitedRedirectHandler(self.settings.mcp_max_redirects))
        req = request.Request(url, headers={"User-Agent": "Mozilla/5.0 CodexRAG/1.0"})
        with opener.open(req, timeout=self.settings.mcp_timeout_seconds) as resp:
            content_type = (resp.headers.get("Content-Type") or "").lower()
            if "text" not in content_type and "html" not in content_type:
                raise ValueError("non_text_content_type_blocked")
            payload = resp.read(self.settings.mcp_max_response_bytes + 1)
            if len(payload) > self.settings.mcp_max_response_bytes:
                raise ValueError("response_too_large")
            final_url = resp.geturl()
        html_text = payload.decode("utf-8", errors="ignore")
        soup = BeautifulSoup(html_text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        text = soup.get_text("\n", strip=True)
        text = html.unescape(text)
        return {"url": final_url, "title": title, "text": text, "content_type": content_type}

    @staticmethod
    def _extract_result_url(raw_url: str) -> str:
        parsed = urlparse(raw_url)
        if parsed.netloc.endswith("duckduckgo.com"):
            params = parse.parse_qs(parsed.query)
            target = params.get("uddg", [""])[0]
            return parse.unquote(target) or raw_url
        return raw_url
