from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class CompanyResult:
    name: str
    cin: str = ""
    source_type: str = "uploaded"
    source_label: str = "User Uploaded Document"
    retrieved_at: str = ""
    document_ids: list[str] = field(default_factory=list)
    available_years: list[str] = field(default_factory=list)
    status: str = "available"
    notes: str = ""


class CompanyDataProvider(ABC):
    provider_id: str = "base"
    source_type: str = "uploaded"

    @abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def search(self, query: str) -> list[CompanyResult]:
        raise NotImplementedError

    @abstractmethod
    def metadata(self) -> dict:
        raise NotImplementedError
