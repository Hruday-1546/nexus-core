"""
Core SDK — the ONLY way modules (Refurbishment, Inventory, HR, ...)
are allowed to reach Foundation Core data. Never import psycopg2 / the
ORM models directly from a module — always go through this client.
"""
from typing import Dict, List, Optional
import httpx


class CoreSDK:
    """Centralized client to Foundation Core APIs."""

    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}
        self._client = httpx.AsyncClient(base_url=self.base_url, headers=self.headers)

        self.assets = self.Assets(self._client)
        self.employees = self.Employees(self._client)
        self.suppliers = self.Suppliers(self._client)
        self.companies = self.Companies(self._client)

    async def close(self):
        await self._client.aclose()

    class Assets:
        def __init__(self, client: httpx.AsyncClient):
            self._client = client

        async def get(self, asset_id: str) -> Dict:
            r = await self._client.get(f"/api/v1/assets/{asset_id}")
            r.raise_for_status()
            return r.json()

        async def get_by_tag(self, asset_tag: str) -> Dict:
            r = await self._client.get(f"/api/v1/assets/tag/{asset_tag}")
            r.raise_for_status()
            return r.json()

        async def create(self, data: Dict) -> Dict:
            r = await self._client.post("/api/v1/assets", json=data)
            r.raise_for_status()
            return r.json()

        async def update(self, asset_id: str, data: Dict) -> Dict:
            r = await self._client.put(f"/api/v1/assets/{asset_id}", json=data)
            r.raise_for_status()
            return r.json()

        async def list(self, filters: Optional[Dict] = None) -> List[Dict]:
            r = await self._client.get("/api/v1/assets", params=filters or {})
            r.raise_for_status()
            return r.json()

    class Employees:
        def __init__(self, client: httpx.AsyncClient):
            self._client = client

        async def get(self, employee_id: str) -> Dict:
            r = await self._client.get(f"/api/v1/employees/{employee_id}")
            r.raise_for_status()
            return r.json()

        async def list(self, filters: Optional[Dict] = None) -> List[Dict]:
            r = await self._client.get("/api/v1/employees", params=filters or {})
            r.raise_for_status()
            return r.json()

    class Suppliers:
        def __init__(self, client: httpx.AsyncClient):
            self._client = client

        async def get(self, supplier_id: str) -> Dict:
            r = await self._client.get(f"/api/v1/suppliers/{supplier_id}")
            r.raise_for_status()
            return r.json()

        async def list(self, filters: Optional[Dict] = None) -> List[Dict]:
            r = await self._client.get("/api/v1/suppliers", params=filters or {})
            r.raise_for_status()
            return r.json()

    class Companies:
        def __init__(self, client: httpx.AsyncClient):
            self._client = client

        async def get(self, company_id: str) -> Dict:
            r = await self._client.get(f"/api/v1/companies/{company_id}")
            r.raise_for_status()
            return r.json()

        async def list(self, filters: Optional[Dict] = None) -> List[Dict]:
            r = await self._client.get("/api/v1/companies", params=filters or {})
            r.raise_for_status()
            return r.json()
