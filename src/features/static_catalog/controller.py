# 管理游戏资料库页面的冻结请求与分页状态。
"""Qt-free controller for the read-only static catalog page."""

from __future__ import annotations

from collections import OrderedDict  # KO overlay
from collections.abc import Callable, Mapping  # KO overlay

from src.features.static_catalog.contracts import (
    GLOBAL_DOMAIN_KEY,
    CatalogDetail,
    CatalogPage,
    CatalogRelationPage,
    StaticCatalogRequest,
)
from src.services.static_catalog.service import StaticCatalogService
from src.i18n_search import catalog_terms as _ko_catalog_terms, search_expanded_pages as _ko_search_pages  # KO overlay


class StaticCatalogController:
    PAGE_SIZE = 50

    def __init__(self, service: StaticCatalogService) -> None:
        self._service = service
        self._request: StaticCatalogRequest | None = None
        # KO overlay: merged rows of Korean queries per (domain, query, frozen request), so paging reuses them.
        self._ko_results: OrderedDict = OrderedDict()

    @property
    def request(self) -> StaticCatalogRequest:
        if self._request is None:
            self._request = self._service.start_request()
        return self._request

    def refresh_release(self) -> StaticCatalogRequest:
        self._request = self._service.start_request()
        self._ko_results.clear()  # KO overlay: a new frozen release never reuses merged rows
        return self._request

    def search(self, *, domain_key: str, query: str, offset: int = 0) -> CatalogPage:
        # KO overlay: the SQL LIKE search only knows Chinese text.  While the overlay is active, a Korean query also
        # searches the Chinese names (or words) it stands for and the rows are merged (_ko_search).  Otherwise
        # (zh-CN, inactive overlay, Chinese or pinyin query, no matching name) catalog_terms returns the query
        # alone and the upstream call below runs unchanged.
        terms = _ko_catalog_terms(query, domain=domain_key or GLOBAL_DOMAIN_KEY)
        if len(terms) > 1:
            return self._ko_search(domain_key or GLOBAL_DOMAIN_KEY, query, offset, terms)
        return self._service.search(
            self.request,
            domain_key=domain_key or GLOBAL_DOMAIN_KEY,
            query=query,
            offset=offset,
            limit=self.PAGE_SIZE,
        )

    def _ko_search(self, domain_key: str, query: str, offset: int, terms: tuple[str, ...]) -> CatalogPage:
        """KO overlay: one page of a Korean query (src.i18n_search.search_expanded_pages over ``terms``).

        The frozen release is checked once per call, as upstream's search does, then every term is read for
        ``offset + PAGE_SIZE`` rows through the same providers (no per-term check, no paging through all rows);
        terms after the first are read within i18n_search's time budget, and the merged rows are cached per
        (domain, query, request) so that paging only reads the rows it still needs.
        """
        request = self.request
        fetch = self._ko_provider_fetch(request, domain_key)
        if fetch is None:  # a service without the 2.4.0 internals: the public call per term (one check each)
            def fetch(term: str, term_offset: int, term_limit: int) -> CatalogPage:
                return self._service.search(
                    request, domain_key=domain_key, query=term, offset=term_offset, limit=term_limit,
                )
        else:
            self._service._ensure_request_unchanged(request)
        return _ko_search_pages(
            fetch, query, offset=offset, limit=self.PAGE_SIZE,
            key=lambda item: (item.domain_key, item.record_id),
            terms=terms, cache=self._ko_results, cache_key=(domain_key, query, request),
            page_cap=int(getattr(self._service, "MAX_PAGE_SIZE", 100) or 100),
        )

    def _ko_provider_fetch(
        self, request: StaticCatalogRequest, domain_key: str,
    ) -> Callable[[str, int, int], CatalogPage] | None:
        """KO overlay: StaticCatalogService.search for one term minus its release check, or None.

        Same provider calls and arguments as the service (2.4.0 ``_providers``; a domain search reads one
        provider, the global search reads every provider up to ``offset + limit`` rows and merges by title).
        None when the service lacks those internals or the domain is unknown (the public call then raises
        upstream's own error).
        """
        service = self._service
        providers = getattr(service, "_providers", None)
        if not isinstance(providers, Mapping) or not callable(getattr(service, "_ensure_request_unchanged", None)):
            return None
        cap = int(getattr(service, "MAX_PAGE_SIZE", 100) or 100)
        if domain_key != GLOBAL_DOMAIN_KEY:
            provider = providers.get(domain_key)
            if provider is None:
                return None
            release = request.release_for(domain_key)

            def fetch_domain(term: str, offset: int, limit: int) -> CatalogPage:
                return provider.search(
                    release, query=term.strip(), offset=max(0, int(offset)), limit=max(1, min(cap, int(limit))),
                )

            return fetch_domain

        def fetch_all(term: str, offset: int, limit: int) -> CatalogPage:
            safe_offset = max(0, int(offset))
            safe_limit = max(1, min(cap, int(limit)))
            requested = safe_offset + safe_limit
            pages = [
                provider.search(
                    request.release_for(provider.domain.key), query=term.strip(), offset=0, limit=requested,
                )
                for provider in providers.values()
            ]
            merged = sorted(
                (item for page in pages for item in page.items),
                key=lambda item: (item.title.casefold(), item.domain_key, item.record_id),
            )
            return CatalogPage(
                items=tuple(merged[safe_offset:requested]),
                total=sum(page.total for page in pages),
                offset=safe_offset,
                limit=safe_limit,
            )

        return fetch_all

    def detail(self, *, domain_key: str, record_id: str) -> CatalogDetail | None:
        return self._service.detail(
            self.request,
            domain_key=domain_key,
            record_id=record_id,
        )

    def relations(
        self,
        *,
        domain_key: str,
        record_id: str,
        relation_kind: str,
        offset: int = 0,
    ) -> CatalogRelationPage:
        return self._service.relations(
            self.request,
            domain_key=domain_key,
            record_id=record_id,
            relation_kind=relation_kind,
            offset=offset,
            limit=self.PAGE_SIZE,
        )

    def close(self) -> None:
        self._service.close()
        self._request = None
        self._ko_results.clear()  # KO overlay
